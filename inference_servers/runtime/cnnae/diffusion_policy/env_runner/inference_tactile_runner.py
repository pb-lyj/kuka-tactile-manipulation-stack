"""
触觉真机推理环境运行器，用于真机触觉串行执行推理
"""

import torch
import os
import numpy as np
import hydra
from pathlib import Path
from collections import deque

import yaml
from datetime import datetime
import importlib
import dill
from argparse import ArgumentParser
from diffusion_policy.common.pytorch_util import dict_apply
from diffusion_policy.policy.base_image_policy import BaseImagePolicy


class InferenceTactileRunner:
    """
    触觉真机推理运行器
    基于DPRunner，增加触觉数据处理能力
    """

    def __init__(
        self,
        eval_episodes=20,
        max_steps=300,
        n_obs_steps=3,
        n_action_steps=8,
        fps=10,
        crf=22,
        tqdm_interval_sec=5.0,
        task_name=None,
    ):
        self.task_name = task_name
        self.eval_episodes = eval_episodes
        self.fps = fps
        self.crf = crf
        self.n_obs_steps = n_obs_steps
        self.n_action_steps = n_action_steps
        self.max_steps = max_steps
        self.tqdm_interval_sec = tqdm_interval_sec

        self.obs = deque(maxlen=n_obs_steps + 1)
        self.env = None

    def stack_last_n_obs(self, all_obs, n_steps):
        """
        堆叠最近n步的观测数据
        支持numpy数组和torch张量
        """
        assert len(all_obs) > 0
        all_obs = list(all_obs)
        if isinstance(all_obs[0], np.ndarray):
            result = np.zeros((n_steps,) + all_obs[-1].shape, dtype=all_obs[-1].dtype)
            start_idx = -min(n_steps, len(all_obs))
            result[start_idx:] = np.array(all_obs[start_idx:])
            if n_steps > len(all_obs):
                # pad
                result[:start_idx] = result[start_idx]
        elif isinstance(all_obs[0], torch.Tensor):
            result = torch.zeros(
                (n_steps,) + all_obs[-1].shape, dtype=all_obs[-1].dtype
            )
            start_idx = -min(n_steps, len(all_obs))
            result[start_idx:] = torch.stack(all_obs[start_idx:])
            if n_steps > len(all_obs):
                # pad
                result[:start_idx] = result[start_idx]
        else:
            raise RuntimeError(f"Unsupported obs type {type(all_obs[0])}")
        return result

    def reset_obs(self):
        """清空观测队列"""
        self.obs.clear()

    def update_obs(self, current_obs):
        """更新观测队列"""
        self.obs.append(current_obs)

    def get_n_steps_obs(self):
        """
        获取n步堆叠的观测数据
        返回字典，每个键对应堆叠后的观测
        """
        assert len(self.obs) > 0, "no observation is recorded, please update obs first"

        result = dict()
        for key in self.obs[0].keys():
            result[key] = self.stack_last_n_obs(
                [obs[key] for obs in self.obs], self.n_obs_steps
            )

        return result

    def get_action(self, policy: BaseImagePolicy, observation=None):
        """
        根据策略和观测获取动作
        支持触觉传感器数据输入

        Args:
            policy: 策略网络
            observation: 当前观测（可选），如果提供则先更新观测队列

        Returns:
            action: 预测的动作序列（取前n_action_steps步）
        """
        device, dtype = policy.device, policy.dtype
        if observation is not None:
            self.obs.append(observation)  # update
        obs = self.get_n_steps_obs()

        # create obs dict
        np_obs_dict = dict(obs)
        # device transfer
        obs_dict = dict_apply(
            np_obs_dict, lambda x: torch.from_numpy(x).to(device=device)
        )

        # run policy
        with torch.no_grad():
            obs_dict_input = {}  # flush unused keys

            # 视觉输入
            if "head_cam" in obs_dict:
                obs_dict_input["head_cam"] = obs_dict["head_cam"].unsqueeze(0)
            if "left_cam" in obs_dict:
                obs_dict_input["left_cam"] = obs_dict["left_cam"].unsqueeze(0)
            if "right_cam" in obs_dict:
                obs_dict_input["right_cam"] = obs_dict["right_cam"].unsqueeze(0)
            if "front_cam" in obs_dict:
                obs_dict_input["front_cam"] = obs_dict["front_cam"].unsqueeze(0)

            # 机器人状态
            if "agent_pos" in obs_dict:
                obs_dict_input["agent_pos"] = obs_dict["agent_pos"].unsqueeze(0)

            # 触觉数据输入（新增）
            if "tactile" in obs_dict:
                obs_dict_input["tactile"] = obs_dict["tactile"].unsqueeze(0)
            if "tactile_left" in obs_dict:
                obs_dict_input["tactile_left"] = obs_dict["tactile_left"].unsqueeze(0)
            if "tactile_right" in obs_dict:
                obs_dict_input["tactile_right"] = obs_dict["tactile_right"].unsqueeze(0)

            # 支持 forces_l/forces_r 键名（训练数据使用的格式）
            if "forces_l" in obs_dict:
                obs_dict_input["forces_l"] = obs_dict["forces_l"].unsqueeze(0)
            if "forces_r" in obs_dict:
                obs_dict_input["forces_r"] = obs_dict["forces_r"].unsqueeze(0)


            action_dict = policy.predict_action(obs_dict_input)

        # device_transfer
        np_action_dict = dict_apply(action_dict, lambda x: x.detach().to("cpu").numpy())
        action = np_action_dict["action"].squeeze(0)[: self.n_action_steps]
        return action

    def run_episode(
        self,
        policy: BaseImagePolicy,
        get_observation_fn,
        execute_action_fn,
        reset_env_fn=None,
        episode_callback_fn=None,
    ):
        """
        运行一个完整的episode

        Args:
            policy: 策略网络
            get_observation_fn: 获取观测的函数，返回观测字典
            execute_action_fn: 执行动作的函数，输入动作，返回是否完成
            reset_env_fn: 重置环境的函数（可选）
            episode_callback_fn: episode结束时的回调函数（可选）

        Returns:
            episode_data: episode的统计数据字典
        """
        # 重置环境
        if reset_env_fn is not None:
            reset_env_fn()

        self.reset_obs()

        # 收集初始观测
        for _ in range(self.n_obs_steps):
            obs = get_observation_fn()
            self.update_obs(obs)

        episode_reward = 0
        episode_length = 0
        done = False

        for step in range(self.max_steps):
            # 获取当前观测
            current_obs = get_observation_fn()

            # 预测动作
            action = self.get_action(policy, current_obs)

            # 执行动作
            for i in range(self.n_action_steps):
                if done:
                    break
                done = execute_action_fn(action[i])
                episode_length += 1

                if episode_length >= self.max_steps:
                    done = True
                    break

            if done:
                break

        episode_data = {
            "episode_length": episode_length,
            "episode_reward": episode_reward,
        }

        if episode_callback_fn is not None:
            episode_callback_fn(episode_data)

        return episode_data
