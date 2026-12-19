"""
触觉策略部署接口
提供模型加载、观测编码和推理功能
"""

import numpy as np
from dp_model import DPTactile
from dp_model_lowdim import DPLowdim


def encode_force_obs(force_left, force_right):
    """
    编码合力观测数据（用于 lowdim 合力策略）

    Args:
        force_left: 左手合力 (3,) [fx, fy, fz] 或 标量列表
        force_right: 右手合力 (3,) [fx, fy, fz] 或 标量列表

    Returns:
        obs: (6,) 拼接的合力向量 [fx_l, fy_l, fz_l, fx_r, fy_r, fz_r]
    """
    force_left = np.asarray(force_left, dtype=np.float32).flatten()
    force_right = np.asarray(force_right, dtype=np.float32).flatten()

    assert force_left.shape == (3,), f"左手合力维度错误: {force_left.shape}, 期望 (3,)"
    assert force_right.shape == (3,), f"右手合力维度错误: {force_right.shape}, 期望 (3,)"

    # 拼接为 6 维向量
    obs = np.concatenate([force_left, force_right])  # (6,)
    return obs


def encode_tactile_obs(tactile_left, tactile_right):
    """
    编码触觉图像观测数据（用于图像策略）

    Args:
        tactile_left: 左手触觉图像 (H, W, C) 或 (C, H, W)
        tactile_right: 右手触觉图像 (H, W, C) 或 (C, H, W)

    Returns:
        obs_dict: {'forces_l': (C, H, W), 'forces_r': (C, H, W)}
    """
    tactile_left = np.asarray(tactile_left, dtype=np.float32)
    tactile_right = np.asarray(tactile_right, dtype=np.float32)

    # 如果输入是 (H, W, C)，转换为 (C, H, W)
    if tactile_left.ndim == 3 and tactile_left.shape[-1] == 3:
        tactile_left = np.moveaxis(tactile_left, -1, 0)
    if tactile_right.ndim == 3 and tactile_right.shape[-1] == 3:
        tactile_right = np.moveaxis(tactile_right, -1, 0)

    return {
        "forces_l": tactile_left,
        "forces_r": tactile_right,
    }


def get_model(checkpoint_path, device="cuda"):
    """加载触觉图像策略模型"""
    return DPTactile(checkpoint_path, device=device)


def get_lowdim_model(checkpoint_path, device="cuda"):
    """加载合力策略模型（lowdim）"""
    return DPLowdim(checkpoint_path, device=device)


def eval(model, tactile_left, tactile_right):
    obs = encode_tactile_obs(tactile_left, tactile_right)
    actions = model.get_action(obs)
    return actions


def reset_model(model):
    model.reset_obs()
