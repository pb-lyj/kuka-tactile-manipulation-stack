"""
ACT触觉策略部署模块
集成模型加载、推理逻辑和接口函数
"""
import os
import yaml
from typing import Any, Dict, Optional, Tuple
import numpy as np
import torch
from pathlib import Path
from policy import ACTPolicy


# ============================================================================
# 推理引擎类
# ============================================================================

class InferenceACTRunner:
    """
    ACT推理引擎
    把“单步观测”变成“单步动作”，并管理推理时序状态。

    支持两种模式：
    1. 直接预测模式：每次返回一个动作（外部维护动作队列）
    2. 时序聚合模式：对多个时间步的预测进行指数加权平均
    """

    def __init__(self, chunk_size=30, temporal_agg=False, camera_names=['forces_l', 'forces_r'], action_dim=3):
        self.chunk_size = chunk_size
        self.temporal_agg = temporal_agg
        self.camera_names = camera_names
        self.action_dim = action_dim

        if temporal_agg:
            # 时序聚合：存储所有时间步的动作预测
            # all_time_actions[t, q] = 在时间步t预测的第q个动作
            self.all_time_actions = torch.zeros([chunk_size, chunk_size, action_dim])
            self.query_frequency = 1  # 每步都查询
            self.num_queries = 0  # 当前时间步计数器

    def reset(self):
        """重置推理状态"""
        if self.temporal_agg:
            self.all_time_actions = torch.zeros([self.chunk_size, self.chunk_size, self.action_dim])
            self.num_queries = 0

    def get_action(self, policy, qpos, image_dict, device):
        """
        执行推理获取动作

        Args:
            policy: ACT策略模型
            qpos: 机器人状态 (state_dim,) numpy数组
            image_dict: 图像字典 {"forces_l": (3,20,20), "forces_r": (3,20,20)}
            device: torch设备

        Returns:
            action: 当前动作 (action_dim,) numpy数组
        """
        # 准备输入
        qpos_tensor = torch.from_numpy(qpos).float().to(device).unsqueeze(0)  # (1, state_dim)

        # 堆叠图像
        image_list = []
        for cam_name in self.camera_names:
            if cam_name in image_dict:
                img = image_dict[cam_name]  # (3, 20, 20) numpy
                img_tensor = torch.from_numpy(img).float().to(device)
                image_list.append(img_tensor)
            else:
                raise ValueError(f"缺少相机 {cam_name} 的图像数据")

        all_cam_images = torch.stack(image_list, dim=0).unsqueeze(0)  # (1, num_cam, 3, 20, 20)

        # 推理
        if self.temporal_agg:
            return self._get_action_temporal_agg(policy, qpos_tensor, all_cam_images)
        else:
            return self._get_action_queue(policy, qpos_tensor, all_cam_images)

    def _get_action_direct(self, policy, qpos_tensor, all_cam_images):
        """直接预测模式：返回第一个动作"""
        with torch.no_grad():
            all_actions = policy(qpos_tensor, all_cam_images)  # (1, chunk_size, action_dim)
        return all_actions[0, 0].cpu().numpy()

    def _get_action_queue(self, policy, qpos_tensor, all_cam_images):
        """队列预测模式：返回完整动作序列"""
        with torch.no_grad():
            all_actions = policy(qpos_tensor, all_cam_images)  # (1, chunk_size, action_dim)
        return all_actions[0].cpu().numpy()  # (chunk_size, action_dim)

    def _get_action_temporal_agg(self, policy, qpos_tensor, all_cam_images):
        """时序聚合模式：对当前步的多个预测进行加权平均"""
        # 每隔query_frequency步执行推理
        if self.num_queries % self.query_frequency == 0:
            with torch.no_grad():
                all_actions = policy(qpos_tensor, all_cam_images)  # (1, chunk_size, action_dim)
            self.all_time_actions[self.num_queries, :] = all_actions[0].cpu()

        # 提取当前步的所有预测
        actions_for_curr_step = self.all_time_actions[:, self.num_queries]  # (chunk_size, action_dim)

        # 过滤未初始化的预测
        actions_populated = torch.all(actions_for_curr_step != 0, dim=1)
        actions_for_curr_step = actions_for_curr_step[actions_populated]

        if len(actions_for_curr_step) == 0:
            action = np.zeros(self.action_dim, dtype=np.float32)
        else:
            # 指数加权平均
            k = 0.01
            exp_weights = np.exp(-k * np.arange(len(actions_for_curr_step)))
            exp_weights = exp_weights / exp_weights.sum()
            exp_weights = torch.from_numpy(exp_weights).float().unsqueeze(dim=1)

            action_tensor = (actions_for_curr_step * exp_weights).sum(dim=0)
            action = action_tensor.numpy()

        # 更新计数器
        self.num_queries += 1
        if self.num_queries >= self.chunk_size:
            self.num_queries = 0
            self.all_time_actions = torch.zeros([self.chunk_size, self.chunk_size, self.action_dim])

        return action


# ============================================================================
# 模型封装类
# ============================================================================

class ACTTactile:
    """
    ACT触觉策略封装类
    模型资产管理 + 配置解析 + 对外提供统一 get_action/reset 接口。

    封装模型加载、推理和状态管理
    """

    def __init__(self, ckpt_path: str, config_path: str = None, device="cuda", temporal_agg=False):
        """
        初始化ACT触觉策略

        Args:
            ckpt_path: 检查点路径 (policy_best.ckpt 或 policy_last.ckpt)
            config_path: 配置文件路径 (config.yaml)
            device: 推理设备
            temporal_agg: 是否使用时序聚合
        """
        self.device = torch.device(device)
        self.temporal_agg = temporal_agg

        # 加载配置和模型
        self.policy, config, policy_cfg, self.norm_stats_cfg = self._load_policy(ckpt_path, config_path)

        # 提取配置参数
        self.num_queries = policy_cfg['num_queries']
        self.chunk_size = self.num_queries
        self.camera_names = policy_cfg['camera_names']
        self.state_dim = policy_cfg['state_dim']
        self.action_dim = policy_cfg.get('action_dim', 3)

        # 创建推理运行器
        self.runner = InferenceACTRunner(
            chunk_size=self.chunk_size,
            temporal_agg=temporal_agg,
            camera_names=self.camera_names,
            action_dim=self.action_dim
        )

        print(f"ACT触觉模型加载完成")
        print(f"  checkpoint: {ckpt_path}")
        print(f"  chunk_size: {self.chunk_size}")
        print(f"  temporal_agg: {self.temporal_agg}")
        print(f"  camera_names: {self.camera_names}")
        print(f"  state_dim: {self.state_dim}, action_dim: {self.action_dim}")

    def _load_policy(self,
                     ckpt_path = '~/lyj/Tac_ACT/ckpt/tactile_test_AIDO_layer2/policy_best.ckpt',
                     config_path = '~/lyj/Tac_ACT/act-plus-plus/wandb/run-20251229_022606-isckam91/files/config.yaml'):
        """
        从检查点加载策略模型

        Args:
            ckpt_path: checkpoint文件路径（只包含权重）
            config_path: 配置文件路径（YAML格式），如果为None则自动查找

        Returns:
            policy: 加载的策略模型
            config: 配置字典
            stats: 数据集统计信息（归一化参数）
        """


        # 加载 YAML 配置
        config, policy_cfg, norm_stats_cfg, actuator_cfg = load_wandb_yaml_configs(config_path)

        # 提取策略配置
        policy_class = config['policy_class']

        # 将 config 中的必需参数合并到 policy_cfg（build_ACT_model_and_optimizer 需要）
        required_params = ['ckpt_dir', 'policy_class', 'task_name', 'seed', 'num_steps']
        for param in required_params:
            if param in config and param not in policy_cfg:
                policy_cfg[param] = config[param]
                print(f"  合并参数: {param} = {config[param]}")

        # 类型转换：将YAML加载的字符串转换为正确的数值类型
        numeric_params = {
            'lr_backbone': float,
            'lr': float,
            'weight_decay': float,
            'kl_weight': float,
            'hidden_dim': int,
            'dim_feedforward': int,
            'enc_layers': int,
            'dec_layers': int,
            'nheads': int,
            'num_queries': int,
            'state_dim': int,
            'camera_names': list,  # 保持不变
            'backbone': str,       # 保持不变
        }

        for key, dtype in numeric_params.items():
            if key in policy_cfg:
                if dtype in (int, float):
                    try:
                        policy_cfg[key] = dtype(policy_cfg[key])
                    except (ValueError, TypeError):
                        pass  # 已经是正确类型或无法转换

        print(f"policy_cfg 包含的参数: {list(policy_cfg.keys())}")

        # 在 ACTPolicy 初始化前添加可能缺失的默认值
        policy_cfg.setdefault('backbone_type', 'resnet')
        policy_cfg.setdefault('cnnae_checkpoint', None)
        policy_cfg.setdefault('cnnae_freeze', True)

        # 创建策略
        if policy_class == 'ACT':
            policy = ACTPolicy(policy_cfg)
        else:
            raise NotImplementedError(f"不支持的策略类型: {policy_class}")

        # 加载权重（只加载权重，不使用deserialize）
        state_dict = torch.load(ckpt_path, map_location=self.device, weights_only=False)

        # 处理不同的权重格式
        if isinstance(state_dict, dict):
            if 'model_state_dict' in state_dict:
                # 完整的checkpoint格式
                weights = state_dict['model_state_dict']  # 保存时不是仅有权重
                print(f"加载权重: 完整checkpoint格式")
            elif 'model' in state_dict:
                weights = state_dict['model']
                print(f"加载权重: model字段")
            else:
                # 直接是state_dict
                weights = state_dict
                print(f"加载权重: 直接state_dict")

            # 检查是否需要添加 'model.' 前缀
            # ACTPolicy 的权重应该在 'model' 子模块下
            sample_key = next(iter(weights.keys()))
            if not sample_key.startswith('model.'):
                # 需要添加前缀
                weights = {'model.' + k: v for k, v in weights.items()}
                print(f"  添加 'model.' 前缀到所有权重键")

            policy.load_state_dict(weights)
        else:
            raise ValueError(f"不支持的权重格式: {type(state_dict)}")

        # 移动到设备并设置为评估模式
        policy.to(self.device)
        policy.eval()

        return policy, config, policy_cfg, norm_stats_cfg


    def get_action(self, qpos, image_dict):
        """
        执行推理获取单个动作（用于在线控制循环）

        Args:
            qpos: 机器人状态 (state_dim,) numpy数组（原始值，会自动归一化）
            image_dict: 图像字典 {"forces_l": (3,20,20), "forces_r": (3,20,20)}

        Returns:
            action: 当前动作 (action_dim,) numpy数组（原始值，已反归一化）
        """
        # 归一化 qpos
        if self.norm_stats_cfg is not None:
            qpos_normalized = self._normalize_qpos(qpos)
        else:
            qpos_normalized = qpos

        # 推理
        action_normalized = self.runner.get_action(self.policy, qpos_normalized, image_dict, self.device)

        # 反归一化 action
        if self.norm_stats_cfg is not None:
            action = self._unnormalize_action(action_normalized)
        else:
            action = action_normalized

        return action


    def _normalize_qpos(self, qpos):
        """归一化状态"""
        qpos_mean = self.norm_stats_cfg['qpos_mean']
        qpos_std = self.norm_stats_cfg['qpos_std']
        return (qpos - qpos_mean) / qpos_std

    def _unnormalize_action(self, action):
        """反归一化动作"""
        action_mean = self.norm_stats_cfg['action_mean']
        action_std = self.norm_stats_cfg['action_std']
        return action * action_std + action_mean

    def reset(self):
        """重置模型状态"""
        self.runner.reset()


# ============================================================================
# 接口函数
# ============================================================================

def encode_tactile_obs(tactile_left, tactile_right, qpos):
    """
    编码触觉观测数据

    Args:
        tactile_left: 左手触觉 (20,20,3) 或 (3,20,20)
        tactile_right: 右手触觉 (20,20,3) 或 (3,20,20)
        qpos: 机器人状态 (state_dim,)

    Returns:
        obs: {"forces_l": (3,20,20), "forces_r": (3,20,20), "qpos": (state_dim,)}
    """
    tactile_left = np.asarray(tactile_left, dtype=np.float32)
    tactile_right = np.asarray(tactile_right, dtype=np.float32)
    qpos = np.asarray(qpos, dtype=np.float32)

    # 格式转换: (H,W,C) → (C,H,W)
    if tactile_left.ndim == 3 and tactile_left.shape[-1] == 3:
        tactile_left = np.moveaxis(tactile_left, -1, 0)
    if tactile_right.ndim == 3 and tactile_right.shape[-1] == 3:
        tactile_right = np.moveaxis(tactile_right, -1, 0)

    return {
        "forces_l": tactile_left,
        "forces_r": tactile_right,
        "qpos": qpos,
    }


def get_model(checkpoint_path, config_path=None, device="cuda", temporal_agg=False):
    """
    加载ACT模型

    Args:
        checkpoint_path: 模型检查点路径（权重文件）
        config_path: 配置文件路径（YAML），如果为None则自动查找
        device: 推理设备
        temporal_agg: 是否使用时序聚合

    Returns:
        ACTTactile实例
    """
    return ACTTactile(checkpoint_path, config_path=config_path, device=device, temporal_agg=temporal_agg)


def reset_model(model):
    """重置模型状态"""
    model.reset()

def load_wandb_yaml_configs(
    yaml_path: str,
) -> Tuple[Dict[str, Any], Dict[str, Any], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    读取 wandb 导出的 config.yaml，并返回：
      - config: 顶层标量/list 配置（剥离 value）
      - policy_cfg: policy_config.value（剥离 value）
      - norm_stats_cfg: norm_stats.value（剥离 value），可能为 None
      - actuator_cfg: actuator_config.value（剥离 value），可能为 None

    规则：
      - 丢弃 _wandb
      - 顶层 key 必须是 {value: ...} 结构，否则直接放入 config
      - 递归剥离所有层级的 {"value": ...}
    """
    with open(yaml_path, "r") as f:
        raw = yaml.safe_load(f)

    config: Dict[str, Any] = {}
    policy_cfg: Dict[str, Any] = {}
    norm_stats_cfg: Optional[Dict[str, Any]] = None
    actuator_cfg: Optional[Dict[str, Any]] = None

    for key, wrapped in (raw or {}).items():
        if key == "_wandb":
            continue

        # 非 wandb value 结构：兜底进 config
        if not isinstance(wrapped, dict) or "value" not in wrapped:
            config[key] = _unwrap_value_recursive(wrapped)
            continue

        value = _unwrap_value_recursive(wrapped["value"])

        # 分流三个你关心的 dict cfg
        if key == "policy_config" and isinstance(value, dict):
            policy_cfg = value
        elif key == "norm_stats" and isinstance(value, dict):
            norm_stats_cfg = value
        elif key == "actuator_config" and isinstance(value, dict):
            actuator_cfg = value
        else:
            # 其余顶层键：无论标量/list/dict，都进 config（你要更严格也可改）
            config[key] = value

    return config, policy_cfg, norm_stats_cfg, actuator_cfg


def _unwrap_value_recursive(obj: Any) -> Any:
    """递归剥离 {"value": ...} 包装；dict/list/scalar 全支持。"""
    if isinstance(obj, dict):
        if set(obj.keys()) == {"value"}:
            return _unwrap_value_recursive(obj["value"])
        return {k: _unwrap_value_recursive(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_unwrap_value_recursive(x) for x in obj]
    return obj
