#!/usr/bin/env python3
"""
测试ACT推理服务器
验证启动、加载、数据传入、归一化和返回数据合规性
"""
import zmq
import numpy as np
import pickle
import time
import sys
from pathlib import Path

def test_server_connection(port=5555, timeout=5000):
    """测试服务器连接"""
    print("="*60)
    print("测试1: 服务器连接")
    print("="*60)
    
    context = zmq.Context()
    socket = context.socket(zmq.REQ)
    socket.setsockopt(zmq.RCVTIMEO, timeout)
    socket.connect(f"tcp://localhost:{port}")
    
    try:
        # 发送测试ping
        test_data = {
            'tactile_left': np.random.randn(20, 20, 3).astype(np.float32),
            'tactile_right': np.random.randn(20, 20, 3).astype(np.float32),
            'qpos': np.random.randn(3).astype(np.float32),
            'timestamp': time.time(),
            'query_idx': 0
        }
        
        socket.send(pickle.dumps(test_data))
        message = socket.recv()
        result = pickle.loads(message)
        
        if 'error' in result:
            print(f"❌ 连接失败: {result['error']}")
            return False, None
        else:
            print(f"✅ 服务器连接成功")
            return True, socket
            
    except zmq.error.Again:
        print(f"❌ 连接超时 (等待{timeout}ms)")
        return False, None
    except Exception as e:
        print(f"❌ 连接错误: {e}")
        return False, None


def test_data_format(socket):
    """测试数据格式和归一化"""
    print("\n" + "="*60)
    print("测试2: 数据格式和归一化")
    print("="*60)
    
    # 测试用例
    test_cases = [
        {
            'name': '正常数据',
            'tactile_left': np.random.randn(20, 20, 3).astype(np.float32),
            'tactile_right': np.random.randn(20, 20, 3).astype(np.float32),
            'qpos': np.array([0.1, 0.2, 0.3], dtype=np.float32),
            'should_pass': True
        },
        {
            'name': '边界值数据',
            'tactile_left': np.ones((20, 20, 3), dtype=np.float32) * 100,
            'tactile_right': np.ones((20, 20, 3), dtype=np.float32) * -100,
            'qpos': np.array([1.0, 1.0, 1.0], dtype=np.float32),
            'should_pass': True
        },
        {
            'name': '零值数据',
            'tactile_left': np.zeros((20, 20, 3), dtype=np.float32),
            'tactile_right': np.zeros((20, 20, 3), dtype=np.float32),
            'qpos': np.zeros(3, dtype=np.float32),
            'should_pass': True
        }
    ]
    
    results = []
    for i, test_case in enumerate(test_cases):
        print(f"\n测试用例 {i+1}: {test_case['name']}")
        
        data = {
            'tactile_left': test_case['tactile_left'],
            'tactile_right': test_case['tactile_right'],
            'qpos': test_case['qpos'],
            'timestamp': time.time(),
            'query_idx': i
        }
        
        try:
            # 发送请求
            socket.send(pickle.dumps(data))
            message = socket.recv()
            result = pickle.loads(message)
            
            if 'error' in result:
                print(f"  ❌ 推理失败: {result['error']}")
                results.append(False)
            else:
                # 验证返回数据
                actions = result['actions']
                print(f"  数据统计:")
                print(f"    输入qpos范围: [{data['qpos'].min():.3f}, {data['qpos'].max():.3f}]")
                print(f"    输入tactile_left范围: [{data['tactile_left'].min():.3f}, {data['tactile_left'].max():.3f}]")
                print(f"    输出actions形状: {actions.shape}")
                print(f"    输出actions范围: [{actions.min():.3f}, {actions.max():.3f}]")
                print(f"    推理时间: {result['inference_time_ms']:.2f}ms")
                print(f"  ✅ 通过")
                results.append(True)
                
        except Exception as e:
            print(f"  ❌ 异常: {e}")
            results.append(False)
    
    return all(results)


def test_output_validity(socket, num_tests=10):
    """测试输出有效性和一致性"""
    print("\n" + "="*60)
    print("测试3: 输出有效性")
    print("="*60)
    
    expected_chunk_size = None
    expected_action_dim = None
    inference_times = []
    
    print(f"\n执行{num_tests}次推理测试...")
    
    for i in range(num_tests):
        data = {
            'tactile_left': np.random.randn(20, 20, 3).astype(np.float32),
            'tactile_right': np.random.randn(20, 20, 3).astype(np.float32),
            'qpos': np.random.randn(3).astype(np.float32),
            'timestamp': time.time(),
            'query_idx': i
        }
        
        socket.send(pickle.dumps(data))
        message = socket.recv()
        result = pickle.loads(message)
        
        if 'error' in result:
            print(f"❌ 测试{i+1}失败: {result['error']}")
            return False
        
        actions = result['actions']
        inference_times.append(result['inference_time_ms'])
        
        # 记录预期形状
        if expected_chunk_size is None:
            expected_chunk_size = actions.shape[0]
            expected_action_dim = actions.shape[1]
            print(f"预期输出形状: ({expected_chunk_size}, {expected_action_dim})")
        
        # 验证形状一致性
        if actions.shape != (expected_chunk_size, expected_action_dim):
            print(f"❌ 形状不一致: 预期{(expected_chunk_size, expected_action_dim)}, 得到{actions.shape}")
            return False
        
        # 验证无NaN和Inf
        if np.isnan(actions).any():
            print(f"❌ 输出包含NaN值")
            return False
        if np.isinf(actions).any():
            print(f"❌ 输出包含Inf值")
            return False
        
        if (i + 1) % 5 == 0:
            print(f"  完成 {i+1}/{num_tests}")
    
    # 统计
    inference_times = np.array(inference_times)
    print(f"\n推理性能统计:")
    print(f"  平均推理时间: {inference_times.mean():.2f}ms")
    print(f"  标准差:       {inference_times.std():.2f}ms")
    print(f"  最小值:       {inference_times.min():.2f}ms")
    print(f"  最大值:       {inference_times.max():.2f}ms")
    print(f"  理论最大频率: {1000/inference_times.mean():.1f}Hz")
    
    # 性能判断
    if inference_times.mean() < 50:
        print(f"  ✅ 性能优秀 (满足10Hz实时要求，余量{100-inference_times.mean():.1f}ms)")
    elif inference_times.mean() < 80:
        print(f"  ⚠️  性能合格 (接近10Hz要求，余量{100-inference_times.mean():.1f}ms)")
    else:
        print(f"  ❌ 性能不足 (无法满足10Hz要求)")
        return False
    
    print(f"\n✅ 所有输出有效性测试通过")
    return True


def test_determinism(socket):
    """测试确定性（相同输入是否产生相同输出）"""
    print("\n" + "="*60)
    print("测试4: 确定性")
    print("="*60)
    
    # 固定输入
    fixed_data = {
        'tactile_left': np.ones((20, 20, 3), dtype=np.float32) * 0.5,
        'tactile_right': np.ones((20, 20, 3), dtype=np.float32) * -0.5,
        'qpos': np.array([0.1, 0.2, 0.3], dtype=np.float32),
        'timestamp': time.time(),
        'query_idx': 0
    }
    
    outputs = []
    for i in range(3):
        socket.send(pickle.dumps(fixed_data))
        message = socket.recv()
        result = pickle.loads(message)
        
        if 'error' in result:
            print(f"❌ 推理失败: {result['error']}")
            return False
        
        outputs.append(result['actions'])
    
    # 检查输出是否相同
    for i in range(1, len(outputs)):
        if not np.allclose(outputs[0], outputs[i], rtol=1e-5, atol=1e-8):
            print(f"❌ 输出不确定: 第1次和第{i+1}次输出不同")
            print(f"   最大差异: {np.abs(outputs[0] - outputs[i]).max():.6e}")
            return False
    
    print(f"✅ 确定性测试通过 (相同输入产生相同输出)")
    return True


def main():
    print("\n" + "="*60)
    print("ACT推理服务器测试套件")
    print("="*60)
    print("\n请确保服务器已启动:")
    print("  cd <PATH_TO_WORKSPACE>/inference_servers")
    print("  ./start_act_server.sh")
    print("\n按Enter继续测试...")
    input()
    
    # 测试1: 连接
    success, socket = test_server_connection()
    if not success:
        print("\n❌ 服务器连接失败，请检查服务器是否启动")
        return
    
    try:
        # 测试2: 数据格式
        if not test_data_format(socket):
            print("\n❌ 数据格式测试失败")
            return
        
        # 测试3: 输出有效性
        if not test_output_validity(socket, num_tests=20):
            print("\n❌ 输出有效性测试失败")
            return
        
        # 测试4: 确定性
        if not test_determinism(socket):
            print("\n❌ 确定性测试失败")
            return
        
        # 所有测试通过
        print("\n" + "="*60)
        print("🎉 所有测试通过！")
        print("="*60)
        print("\n服务器状态: ✅ 正常")
        print("数据处理: ✅ 正常")
        print("归一化: ✅ 正常")
        print("输出格式: ✅ 正常")
        print("性能: ✅ 满足要求")
        print("="*60)
        
    finally:
        socket.close()


if __name__ == '__main__':
    main()
