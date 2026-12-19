"""
CNN Autoencoder Backbone for DETR
使用预训练的触觉CNN自编码器作为特征提取backbone
"""
import sys
import os
import torch
import torch.nn as nn
from collections import OrderedDict

# Add feature model directory to path
feature_model_path = os.path.join(os.path.dirname(__file__), '../../feature model')
sys.path.insert(0, feature_model_path)

from cnn_autoencoder import TactileCNNEncoder


class CNNAEBackbone(nn.Module):
    """
    CNN-AE Backbone wrapper that outputs features compatible with DETR

    输出格式: {"0": (B, 128, 1, 1)} 以匹配 DETR 的输入要求
    """
    def __init__(self, checkpoint_path, freeze=True):
        super().__init__()

        # Load pre-trained encoder
        self.encoder = TactileCNNEncoder(in_channels=3, latent_dim=128)

        # Load checkpoint if provided
        if checkpoint_path and os.path.exists(checkpoint_path):
            print(f"Loading CNN-AE checkpoint from: {checkpoint_path}")
            checkpoint = torch.load(checkpoint_path, map_location='cpu')

            # Extract encoder state dict from full model checkpoint
            if 'model_state_dict' in checkpoint:
                full_state_dict = checkpoint['model_state_dict']
                encoder_state_dict = OrderedDict()
                for k, v in full_state_dict.items():
                    if k.startswith('encoder.'):
                        # Remove 'encoder.' prefix
                        new_key = k[8:]
                        encoder_state_dict[new_key] = v
                self.encoder.load_state_dict(encoder_state_dict)
                print(f"Loaded encoder weights from checkpoint")
            else:
                print("Warning: 'model_state_dict' not found in checkpoint")
        else:
            print(f"Warning: Checkpoint not found at {checkpoint_path}, using random initialization")

        # Freeze encoder if specified
        if freeze:
            for param in self.encoder.parameters():
                param.requires_grad = False
            print("CNN-AE encoder frozen")

        # Set num_channels for input projection compatibility
        self.num_channels = 128

    def forward(self, x):
        """
        Args:
            x: (B, 3, H, W) input tactile images

        Returns:
            OrderedDict with single key "0" containing (B, 128, 1, 1) features
        """
        # Encode to latent vector (B, 128)
        latent = self.encoder(x)

        # Reshape to (B, 128, 1, 1) for compatibility with DETR
        features = latent.unsqueeze(-1).unsqueeze(-1)

        # Return as OrderedDict to match backbone interface
        out = OrderedDict()
        out["0"] = features

        return out


class CNNAEJoiner(nn.Sequential):
    """
    Joiner that adds positional encoding to CNN-AE backbone output

    Since CNN-AE outputs (B, 128, 1, 1), positional encoding is minimal
    """
    def __init__(self, backbone, position_embedding):
        super().__init__(backbone, position_embedding)
        self.num_channels = backbone.num_channels

    def forward(self, x):
        # Get features from backbone
        xs = self[0](x)  # {"0": (B, 128, 1, 1)}
        out = []
        pos = []

        for name, x in xs.items():
            out.append(x)
            # Compute positional encoding
            pos.append(self[1](x).to(x.dtype))

        return out, pos


def build_cnnae_backbone(args):
    """
    Build CNN-AE backbone

    Args:
        args: Arguments containing:
            - cnnae_checkpoint: Path to pre-trained CNN-AE checkpoint
            - cnnae_freeze: Whether to freeze encoder weights (default: True)

    Returns:
        CNNAEJoiner with backbone and positional encoding
    """
    from .position_encoding import build_position_encoding

    # Get checkpoint path from args
    checkpoint_path = getattr(args, 'cnnae_checkpoint', None)
    freeze = getattr(args, 'cnnae_freeze', True)

    # Default checkpoint path if not specified
    if checkpoint_path is None:
        # Use relative path from detr/models/ to feature model/
        default_checkpoint = os.path.join(
            os.path.dirname(__file__),
            '../../feature model/cnnae_crt_128.pt'
        )
        checkpoint_path = default_checkpoint

    # Build backbone
    backbone = CNNAEBackbone(checkpoint_path, freeze=freeze)

    # Build position encoding
    position_embedding = build_position_encoding(args)

    # Create joiner
    model = CNNAEJoiner(backbone, position_embedding)
    model.num_channels = backbone.num_channels

    return model
