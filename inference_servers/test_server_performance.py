#!/usr/bin/env python3
"""
测试修复后的ACT服务器推理性能
"""
import sys
import numpy as np
import time
from pathlib import Path

# 添加路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT / "act-plus-plus"))

from deploy_policy import get_model, encode_tactile_obs

def test_inference_speed():
    """测试推理速度"""
    print("="*60)
    print("ACT服务器推理性能测试")
    print("="*60)
    
    # 加载模型
    checkpoint_path = PROJECT_ROOT / "act-plus-plus/wandb/dido_cnnae_policy/files/dido_cnnae_policy_best.ckpt"
    config_path = PROJECT_ROOT / "act-plus-plus/wandb/dido_cnnae_policy/files/config.yaml"
    
    print(f"\n加载模型...")
    model = get_model(
        checkpoint_path=str(checkpoint_path),
        config_path=str(config_path),
        device="cuda:0",
        temporal_agg=False
    )
    
    print(f"\n模型参数:")
    print(f"  chunk_size: {model.chunk_size}")
    print(f"  state_dim: {model.state_dim}")
    print(f"  action_dim: {model.action_dim}")
    
    # 准备测试数据
    tactile_left = np.random.randn(20, 20, 3).astype(np.float32)
    tactile_right = np.random.randn(20, 20, 3).astype(np.float32)
    qpos = np.random.randn(model.state_dim).astype(np.float32)
    
    obs = encode_tactile_obs(tactile_left, tactile_right, qpos)
    image_dict = {
        "forces_l": obs["forces_l"],
        "forces_r": obs["forces_r"]
    }
    
    # 预热
    print(f"\n预热中...")
    for _ in range(10):
        _ = model.get_action_sequence(obs['qpos'], image_dict)
    
    # 性能测试
    print(f"\n性能测试 (100次迭代)...")
    times = []
    
    for i in range(100):
        start = time.time()
        actions = model.get_action_sequence(obs['qpos'], image_dict)
        end = time.time()
        
        times.append((end - start) * 1000)  # 转换为毫秒
        
        if (i + 1) % 20 == 0:
            print(f"  进度: {i+1}/100")
    
    # 验证输出
    print(f"\n验证输出:")
    print(f"  输出形状: {actions.shape}")
    print(f"  预期形状: ({model.chunk_size}, {model.action_dim})")
    assert actions.shape == (model.chunk_size, model.action_dim), "输出形状错误！"
    
    # 统计
    times = np.array(times)
    print(f"\n" + "="*60)
    print("性能统计")
    print("="*60)
    print(f"平均推理时间: {times.mean():.2f}ms")
    print(f"标准差:       {times.std():.2f}ms")
    print(f"最小值:       {times.min():.2f}ms")
    print(f"最大值:       {times.max():.2f}ms")
    print(f"中位数:       {np.median(times):.2f}ms")
    print(f"\n理论最大频率: {1000/times.mean():.1f}Hz")
    print(f"10Hz余量:     {100 - times.mean:.1f}ms")
    print("="*60)
    
    # 性能评级
    if times.mean() < 50:
        print("\n✅ 性能优秀：满足10Hz实时要求")
    elif times.mean() < 80:
        print("\n⚠️  性能合格：接近10Hz要求")
    else:
        print("\n❌ 性能不足：无法满足10Hz要求")

if __name__ == '__main__':
    test_inference_speed()
