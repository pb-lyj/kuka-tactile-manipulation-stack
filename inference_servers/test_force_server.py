#!/usr/bin/env python3
"""
测试合力推理服务器
模拟发送合力数据到推理服务器并接收动作

运行方式:
    # Terminal 1: 启动服务器
    conda activate dp_py311
    python dp_f_inference_server.py
    
    # Terminal 2: 运行测试
    python test_force_server.py
"""

import zmq
import numpy as np
import pickle
import time

# 配置
ZMQ_SERVER = "tcp://localhost:5557"
N_OBS_STEPS = 3
N_ACTION_STEPS = 8

def test_single_request():
    """测试单次请求"""
    print("="*60)
    print("测试合力推理服务器 - 单次请求")
    print("="*60)
    
    # 连接服务器
    context = zmq.Context()
    socket = context.socket(zmq.REQ)
    socket.connect(ZMQ_SERVER)
    socket.setsockopt(zmq.RCVTIMEO, 5000)  # 5秒超时
    
    print(f"\n连接到服务器: {ZMQ_SERVER}")
    
    # 模拟3帧合力数据
    force_left_seq = np.array([
        [1.2, -0.5, 3.4],   # 第1帧：[fx, fy, fz]
        [1.3, -0.4, 3.5],   # 第2帧
        [1.4, -0.3, 3.6],   # 第3帧
    ], dtype=np.float32)
    
    force_right_seq = np.array([
        [0.8, 1.1, -2.3],
        [0.9, 1.2, -2.2],
        [1.0, 1.3, -2.1],
    ], dtype=np.float32)
    
    print(f"\n发送数据:")
    print(f"  force_left_seq shape: {force_left_seq.shape}")
    print(f"  force_right_seq shape: {force_right_seq.shape}")
    print(f"\n左手合力序列:")
    print(force_left_seq)
    print(f"\n右手合力序列:")
    print(force_right_seq)
    
    # 构建请求
    request = {
        'force_left_seq': force_left_seq,
        'force_right_seq': force_right_seq,
    }
    
    # 发送请求
    start_time = time.time()
    socket.send(pickle.dumps(request))
    
    # 接收响应
    try:
        response = pickle.loads(socket.recv())
        elapsed = time.time() - start_time
        
        if 'error' in response:
            print(f"\n❌ 服务器错误: {response['error']}")
            return False
        
        # 解析结果
        actions = response['actions']
        inference_time = response['inference_time_ms']
        
        print(f"\n✅ 推理成功!")
        print(f"  总耗时: {elapsed*1000:.1f}ms")
        print(f"  推理时间: {inference_time:.1f}ms")
        print(f"  动作形状: {actions.shape}")
        print(f"\n预测的动作序列:")
        for i, action in enumerate(actions):
            print(f"  Step {i}: {action}")
        
        return True
        
    except zmq.error.Again:
        print(f"\n❌ 请求超时！服务器可能未启动")
        return False
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        socket.close()


def test_continuous_requests(n_requests=5):
    """测试连续多次请求"""
    print("\n" + "="*60)
    print(f"测试合力推理服务器 - 连续{n_requests}次请求")
    print("="*60)
    
    # 连接服务器
    context = zmq.Context()
    socket = context.socket(zmq.REQ)
    socket.connect(ZMQ_SERVER)
    socket.setsockopt(zmq.RCVTIMEO, 5000)
    
    inference_times = []
    
    for req_idx in range(n_requests):
        # 生成随机合力数据
        force_left_seq = np.random.randn(N_OBS_STEPS, 3).astype(np.float32)
        force_right_seq = np.random.randn(N_OBS_STEPS, 3).astype(np.float32)
        
        request = {
            'force_left_seq': force_left_seq,
            'force_right_seq': force_right_seq,
        }
        
        # 发送请求
        start_time = time.time()
        socket.send(pickle.dumps(request))
        
        try:
            response = pickle.loads(socket.recv())
            elapsed = time.time() - start_time
            
            if 'error' in response:
                print(f"[{req_idx+1}/{n_requests}] ❌ 错误: {response['error']}")
                continue
            
            actions = response['actions']
            inference_time = response['inference_time_ms']
            inference_times.append(inference_time)
            
            print(f"[{req_idx+1}/{n_requests}] "
                  f"推理: {inference_time:.1f}ms, "
                  f"总耗时: {elapsed*1000:.1f}ms, "
                  f"动作形状: {actions.shape}")
            
            # 模拟10Hz控制循环（每100ms）
            time.sleep(0.1)
            
        except zmq.error.Again:
            print(f"[{req_idx+1}/{n_requests}] ❌ 超时")
            continue
    
    socket.close()
    
    # 统计
    if len(inference_times) > 0:
        print("\n" + "="*60)
        print("统计结果")
        print("="*60)
        print(f"成功请求数: {len(inference_times)}/{n_requests}")
        print(f"平均推理时间: {np.mean(inference_times):.2f}ms")
        print(f"最大推理时间: {np.max(inference_times):.2f}ms")
        print(f"最小推理时间: {np.min(inference_times):.2f}ms")


def test_10hz_loop():
    """模拟10Hz实时控制循环"""
    print("\n" + "="*60)
    print("测试合力推理服务器 - 10Hz实时控制循环")
    print("="*60)
    
    # 连接服务器
    context = zmq.Context()
    socket = context.socket(zmq.REQ)
    socket.connect(ZMQ_SERVER)
    socket.setsockopt(zmq.RCVTIMEO, 5000)
    
    print("\n模拟10Hz控制循环（10次推理）...\n")
    
    # 初始化：收集3帧观测
    obs_queue = []
    for i in range(N_OBS_STEPS):
        force_left = np.random.randn(3).astype(np.float32)
        force_right = np.random.randn(3).astype(np.float32)
        obs_queue.append((force_left, force_right))
        print(f"初始化 {i+1}/{N_OBS_STEPS}")
    
    # 首次推理
    force_left_seq = np.array([obs[0] for obs in obs_queue])
    force_right_seq = np.array([obs[1] for obs in obs_queue])
    
    request = {
        'force_left_seq': force_left_seq,
        'force_right_seq': force_right_seq,
    }
    
    socket.send(pickle.dumps(request))
    response = pickle.loads(socket.recv())
    
    if 'error' in response:
        print(f"初始推理失败: {response['error']}")
        socket.close()
        return
    
    action_buffer = list(response['actions'])  # 转为列表
    action_idx = 0
    
    print(f"初始推理完成，获得 {len(action_buffer)} 步动作\n")
    
    # 控制循环
    for step in range(10):
        loop_start = time.time()
        
        # 1. 发布当前动作
        if action_idx < len(action_buffer):
            current_action = action_buffer[action_idx]
            print(f"[Step {step}] 发布动作: [{current_action[0]:.3f}, {current_action[1]:.3f}, {current_action[2]:.3f}]")
            action_idx += 1
        
        # 2. 如果动作用完了，重新推理
        if action_idx >= len(action_buffer):
            # 模拟新观测
            new_force_left = np.random.randn(3).astype(np.float32)
            new_force_right = np.random.randn(3).astype(np.float32)
            
            # 更新观测队列
            obs_queue.pop(0)
            obs_queue.append((new_force_left, new_force_right))
            
            # 重新推理
            force_left_seq = np.array([obs[0] for obs in obs_queue])
            force_right_seq = np.array([obs[1] for obs in obs_queue])
            
            request = {
                'force_left_seq': force_left_seq,
                'force_right_seq': force_right_seq,
            }
            
            socket.send(pickle.dumps(request))
            response = pickle.loads(socket.recv())
            
            if 'error' not in response:
                action_buffer = list(response['actions'])
                action_idx = 0
                print(f"  -> 重新推理，获得 {len(action_buffer)} 步动作 (耗时: {response['inference_time_ms']:.1f}ms)")
        
        # 3. 保持10Hz
        elapsed = time.time() - loop_start
        sleep_time = max(0, 0.1 - elapsed)
        time.sleep(sleep_time)
    
    socket.close()
    print("\n✅ 10Hz控制循环测试完成")


if __name__ == "__main__":
    # 测试1：单次请求
    success = test_single_request()
    
    if not success:
        print("\n⚠️  请先启动推理服务器:")
        print("    conda activate dp_py311")
        print("    python dp_f_inference_server.py")
    else:
        # 测试2：连续请求
        time.sleep(1)
        test_continuous_requests(n_requests=5)
        
        # 测试3：10Hz控制循环
        time.sleep(1)
        test_10hz_loop()
        
        print("\n" + "="*60)
        print("✅ 所有测试完成！")
        print("="*60)
