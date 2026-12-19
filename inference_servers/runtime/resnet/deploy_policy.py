"""
触觉策略部署接口
提供模型加载、观测编码和推理功能
"""

import numpy as np
from dp_model import DPTactile


def encode_tactile_obs(tactile_left, tactile_right):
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

    return DPTactile(checkpoint_path, device=device)


def eval(model, tactile_left, tactile_right):
    obs = encode_tactile_obs(tactile_left, tactile_right)
    actions = model.get_action(obs)
    return actions


def reset_model(model):
    model.reset_obs()
