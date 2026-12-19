"""
触觉策略模型封装
支持 DiffusionUnetTactilePolicy
"""

import numpy as np
import torch
import hydra
import dill
import sys
import os

current_file_path = os.path.abspath(__file__)
parent_dir = os.path.dirname(current_file_path)
sys.path.append(parent_dir)

from diffusion_policy.env_runner.inference_tactile_runner import InferenceTactileRunner


class DPTactile:
    def __init__(self, ckpt_file: str, n_obs_steps=3, n_action_steps=8, device="cuda"):
        self.device = device
        self.policy, self.n_obs_steps, self.n_action_steps = self._load_policy(
            ckpt_file, n_obs_steps, n_action_steps
        )
        self.runner = InferenceTactileRunner(
            n_obs_steps=self.n_obs_steps, n_action_steps=self.n_action_steps
        )

    def _load_policy(self, checkpoint, n_obs_steps, n_action_steps):
        payload = torch.load(
            open(checkpoint, "rb"), pickle_module=dill, map_location=self.device
        )
        cfg = payload["cfg"]

        # 从配置中获取步数参数
        if hasattr(cfg, "n_obs_steps"):
            n_obs_steps = cfg.n_obs_steps
        if hasattr(cfg, "n_action_steps"):
            n_action_steps = cfg.n_action_steps

        # 修正pretrained_path为绝对路径
        if hasattr(cfg, 'policy') and hasattr(cfg.policy, 'obs_encoder') and hasattr(cfg.policy.obs_encoder, 'pretrained_path'):
            if cfg.policy.obs_encoder.pretrained_path is not None:
                import os
                pretrained_path = cfg.policy.obs_encoder.pretrained_path
                if not os.path.isabs(pretrained_path):
                    # 转换为绝对路径（相对于dp_tactile目录）
                    base_dir = os.path.dirname(os.path.abspath(__file__))  # dp_tactile目录
                    cfg.policy.obs_encoder.pretrained_path = os.path.join(base_dir, pretrained_path)

        # 创建 workspace 并加载权重
        cls = hydra.utils.get_class(cfg._target_)
        workspace = cls(cfg, output_dir=None)
        workspace.load_payload(payload, exclude_keys=None, include_keys=None)

        # 获取策略
        policy = workspace.model
        if cfg.training.use_ema:
            policy = workspace.ema_model

        device = torch.device(self.device)
        policy.to(device)
        policy.eval()

        return policy, n_obs_steps, n_action_steps

    def update_obs(self, observation):

        self.runner.update_obs(observation)

    def reset_obs(self):

        self.runner.reset_obs()

    def get_action(self, observation=None):

        action = self.runner.get_action(self.policy, observation)
        return action

    def get_last_obs(self):

        return self.runner.obs[-1] if len(self.runner.obs) > 0 else None
