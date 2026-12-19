"""
Lowdim真机推理环境运行器，用于合力等低维数据的串行推理
"""

import torch
import numpy as np
from collections import deque
from diffusion_policy.common.pytorch_util import dict_apply
from diffusion_policy.policy.base_lowdim_policy import BaseLowdimPolicy


class InferenceLowdimRunner:
    """
    Lowdim真机推理运行器
    专门用于低维状态输入（如合力数据）
    """

    def __init__(
        self,
        n_obs_steps=3,
        n_action_steps=8,
    ):
        self.n_obs_steps = n_obs_steps
        self.n_action_steps = n_action_steps
        self.obs = deque(maxlen=n_obs_steps + 1)

    def stack_last_n_obs(self, all_obs, n_steps):
        """
        堆叠最近n步的观测数据

        Args:
            all_obs: 观测队列
            n_steps: 堆叠的步数

        Returns:
            stacked_obs: (n_steps, obs_dim) 堆叠后的观测
        """
        assert len(all_obs) > 0
        all_obs = list(all_obs)

        if isinstance(all_obs[0], np.ndarray):
            result = np.zeros((n_steps,) + all_obs[-1].shape, dtype=all_obs[-1].dtype)
            start_idx = -min(n_steps, len(all_obs))
            result[start_idx:] = np.array(all_obs[start_idx:])
            if n_steps > len(all_obs):
                # 用第一个观测填充
                result[:start_idx] = result[start_idx]
        elif isinstance(all_obs[0], torch.Tensor):
            result = torch.zeros(
                (n_steps,) + all_obs[-1].shape, dtype=all_obs[-1].dtype
            )
            start_idx = -min(n_steps, len(all_obs))
            result[start_idx:] = torch.stack(all_obs[start_idx:])
            if n_steps > len(all_obs):
                result[:start_idx] = result[start_idx]
        else:
            raise RuntimeError(f"Unsupported obs type {type(all_obs[0])}")

        return result

    def reset_obs(self):
        """清空观测队列"""
        self.obs.clear()

    def update_obs(self, current_obs):
        """
        更新观测队列

        Args:
            current_obs: (obs_dim,) numpy数组，单步观测
        """
        if isinstance(current_obs, np.ndarray):
            self.obs.append(current_obs)
        else:
            raise RuntimeError(f"Expected numpy array, got {type(current_obs)}")

    def get_n_steps_obs(self):
        """
        获取n步堆叠的观测数据

        Returns:
            stacked_obs: (n_obs_steps, obs_dim) 堆叠后的观测
        """
        assert len(self.obs) > 0, "No observation recorded, please update obs first"
        return self.stack_last_n_obs(self.obs, self.n_obs_steps)

    def get_action(self, policy: BaseLowdimPolicy, observation=None):
        """
        根据策略和观测获取动作

        Args:
            policy: Lowdim策略网络
            observation: (obs_dim,) 当前观测（可选），如果提供则先更新观测队列

        Returns:
            action: (n_action_steps, action_dim) 预测的动作序列
        """
        device, dtype = policy.device, policy.dtype

        if observation is not None:
            self.update_obs(observation)

        # 获取堆叠的观测: (n_obs_steps, obs_dim)
        stacked_obs = self.get_n_steps_obs()

        # 转换为torch并添加batch维度: (1, n_obs_steps, obs_dim)
        obs_tensor = torch.from_numpy(stacked_obs).to(device=device, dtype=dtype).unsqueeze(0)

        # 构建obs_dict（lowdim策略期望的格式）
        obs_dict = {'obs': obs_tensor}

        # 推理
        with torch.no_grad():
            action_dict = policy.predict_action(obs_dict)

        # 提取动作序列: (1, n_action_steps, action_dim) -> (n_action_steps, action_dim)
        action = action_dict['action'].squeeze(0).cpu().numpy()

        return action
