"""
合力策略模型封装（Lowdim）
支持 DiffusionUnetLowdimPolicy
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

from diffusion_policy.env_runner.inference_lowdim_runner import InferenceLowdimRunner


class DPLowdim:
    """Lowdim策略推理接口（用于合力等低维状态输入）"""

    def __init__(self, ckpt_file: str, n_obs_steps=3, n_action_steps=8, device="cuda"):
        self.device = device
        self.policy, self.n_obs_steps, self.n_action_steps = self._load_policy(
            ckpt_file, n_obs_steps, n_action_steps
        )
        self.runner = InferenceLowdimRunner(
            n_obs_steps=self.n_obs_steps, n_action_steps=self.n_action_steps
        )

    def _load_policy(self, checkpoint, n_obs_steps, n_action_steps):
        """加载模型"""
        payload = torch.load(
            open(checkpoint, "rb"), pickle_module=dill, map_location=self.device
        )
        cfg = payload["cfg"]

        # 从配置中获取步数参数
        if hasattr(cfg, "n_obs_steps"):
            n_obs_steps = cfg.n_obs_steps
        if hasattr(cfg, "n_action_steps"):
            n_action_steps = cfg.n_action_steps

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
        """
        更新观测队列

        Args:
            observation: (obs_dim,) numpy数组，如 (6,) 合力向量
        """
        self.runner.update_obs(observation)

    def reset_obs(self):
        """清空观测队列"""
        self.runner.reset_obs()

    def get_action(self, observation=None):
        """
        获取动作序列

        Args:
            observation: (obs_dim,) 当前观测（可选）

        Returns:
            action: (n_action_steps, action_dim) 动作序列
        """
        action = self.runner.get_action(self.policy, observation)
        return action

    def get_last_obs(self):
        """获取最后一个观测"""
        return self.runner.obs[-1] if len(self.runner.obs) > 0 else None
