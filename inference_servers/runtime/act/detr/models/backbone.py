# Copyright (c) Facebook, Inc. and its affiliates. All Rights Reserved
"""
Backbone modules.
"""
from collections import OrderedDict

import torch
import torch.nn.functional as F
import torchvision
from torch import nn
from torchvision.models._utils import IntermediateLayerGetter
from typing import Dict, List

from ..util.misc import NestedTensor, is_main_process

from .position_encoding import build_position_encoding

import IPython
e = IPython.embed

class FrozenBatchNorm2d(torch.nn.Module):
    """
    BatchNorm2d where the batch statistics and the affine parameters are fixed.

    Copy-paste from torchvision.misc.ops with added eps before rqsrt,
    without which any other policy_models than torchvision.policy_models.resnet[18,34,50,101]
    produce nans.

    在 DETR 类的架构中，由于 Transformer 训练非常消耗显存，通常 Batch Size（批大小）设置得很小。在小 Batch 下，普通的 BatchNorm 会导致统计量不稳定，从而破坏训练。
    因此，通常直接使用预训练（如 ImageNet）好的参数并将其冻结。
    """

    def __init__(self, n):
        super(FrozenBatchNorm2d, self).__init__()
        self.register_buffer("weight", torch.ones(n))
        self.register_buffer("bias", torch.zeros(n))
        self.register_buffer("running_mean", torch.zeros(n))
        self.register_buffer("running_var", torch.ones(n))

    def _load_from_state_dict(self, state_dict, prefix, local_metadata, strict,
                              missing_keys, unexpected_keys, error_msgs):
        num_batches_tracked_key = prefix + 'num_batches_tracked'
        if num_batches_tracked_key in state_dict:
            del state_dict[num_batches_tracked_key]

        super(FrozenBatchNorm2d, self)._load_from_state_dict(
            state_dict, prefix, local_metadata, strict,
            missing_keys, unexpected_keys, error_msgs)

    def forward(self, x):
        # move reshapes to the beginning
        # to make it fuser-friendly
        w = self.weight.reshape(1, -1, 1, 1)
        b = self.bias.reshape(1, -1, 1, 1)
        rv = self.running_var.reshape(1, -1, 1, 1)
        rm = self.running_mean.reshape(1, -1, 1, 1)
        eps = 1e-5
        scale = w * (rv + eps).rsqrt()
        bias = b - rm * scale
        return x * scale + bias


class BackboneBase(nn.Module):

    def __init__(self, backbone: nn.Module, train_backbone: bool, num_channels: int,
                 return_interm_layers: bool, output_layer: str = 'layer4'):
        super().__init__()
        for name, parameter in backbone.named_parameters():
            if not train_backbone or 'layer2' not in name and 'layer3' not in name and 'layer4' not in name:
                parameter.requires_grad_(False)

        # Always return only the specified output layer
        return_layers = {output_layer: "0"}

        self.body = IntermediateLayerGetter(backbone, return_layers=return_layers)
        self.num_channels = num_channels

    def forward(self, tensor):
        xs = self.body(tensor)
        return xs
        # out: Dict[str, NestedTensor] = {}
        # for name, x in xs.items():
        #     m = tensor_list.mask
        #     assert m is not None
        #     mask = F.interpolate(m[None].float(), size=x.shape[-2:]).to(torch.bool)[0]
        #     out[name] = NestedTensor(x, mask)
        # return out


class Backbone(BackboneBase):
    """ResNet backbone with frozen BatchNorm."""
    def __init__(self, name: str,
                 train_backbone: bool,
                 return_interm_layers: bool,
                 dilation: bool,
                 output_layer: str = 'layer4'):
        """
        Args:
            output_layer: Which ResNet layer to use as output.
                         Options: 'layer2' (3×3), 'layer3' (2×2), 'layer4' (1×1)
        """
        backbone = getattr(torchvision.models, name)(
            replace_stride_with_dilation=[False, False, dilation],
            pretrained=is_main_process(), norm_layer=FrozenBatchNorm2d)

        # Determine num_channels based on output layer
        if name in ('resnet18', 'resnet34'):
            channel_map = {'layer2': 128, 'layer3': 256, 'layer4': 512}
        else:  # resnet50, resnet101, resnet152 ???
            # channel_map = {'layer2': 512, 'layer3': 1024, 'layer4': 2048}
            pass

        num_channels = channel_map.get(output_layer, 512)
        print(f"Backbone: {name}, output_layer={output_layer}, num_channels={num_channels}")

        super().__init__(backbone, train_backbone, num_channels, return_interm_layers, output_layer)


class Joiner(nn.Sequential):
    def __init__(self, backbone, position_embedding):
        super().__init__(backbone, position_embedding)

    def forward(self, tensor_list: NestedTensor):
        xs = self[0](tensor_list)
        out: List[NestedTensor] = []
        pos = []
        for name, x in xs.items():
            out.append(x)
            # position encoding
            pos.append(self[1](x).to(x.dtype))

        return out, pos


def build_backbone(args):
    # Check if using CNN-AE backbone
    backbone_type = getattr(args, 'backbone_type', 'resnet')

    if backbone_type == 'cnnae':
        # Use CNN-AE backbone
        from .cnnae_backbone import build_cnnae_backbone
        return build_cnnae_backbone(args)
    else:
        # Use ResNet backbone (default)
        position_embedding = build_position_encoding(args)
        train_backbone = args.lr_backbone > 0
        output_layer = getattr(args, 'backbone_output_layer', 'layer4')

        # 自动判断是否需要中间层: 如果不是 layer4，则需要返回中间层
        return_interm_layers = (output_layer != 'layer4')

        backbone = Backbone(args.backbone, train_backbone, return_interm_layers, args.dilation, output_layer)
        model = Joiner(backbone, position_embedding)
        model.num_channels = backbone.num_channels
        return model
