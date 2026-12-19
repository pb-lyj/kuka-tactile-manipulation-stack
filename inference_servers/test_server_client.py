#!/usr/bin/env python3
"""
测试ACT推理服务器的ZMQ客户端
测试：服务器连接、数据传输、推理功能、返回数据格式
"""
import zmq
import numpy as np
import pickle
import time
import sys

def test_server_connection():
    """测试1: 服务器连接"""
    print("="*60)
    print("测试1: 服务器连接")
    print("="*60)
    
    try:
        context = zmq.Context()
        socket = context.socket(zmq.REQ)
        socket.connect("tcp://localhost:5555")
        socket.setsockopt(zmq.RCVTIMEO, 5000)  # 5秒超时
        
        print("✓ 成功连接到 tcp://localhost:5555")
        return socket
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        print("\n请确保服务器已启动:")
        print("  conda activate act_py38")
        print("  cd <PATH_TO_WORKSPACE>/inference_servers")
        print("  python act_inference_server.py")
        return None

def test_data_transmission(socket):
    """测试2: 数据传输和编码"""
    print("\n" + "="*60)
    print("测试2: 数据传输和编码")
    print("="*60)
    
    # 创建测试数据
    tactile_left = np.random.randn(20, 20, 3).astype(np.float32)
    tactile_right = np.random.randn(20, 20, 3).astype(np.float32)
    qpos = np.array([0.1, -0.2, 0.3], dtype=np.float32)
    
    print(f"\n发送数据:")
    print(f"  tactile_left: {tactile_left.shape} {tactile_left.dtype}")
    print(f"  tactile_right: {tactile_right.shape} {tactile_right.dtype}")
    print(f"  qpos: {qpos} ({qpos.shape} {qpos.dtype})")
    
    # 构建请求
    request_data = {
        'tactile_left': tactile_left,
        'tactile_right': tactile_right,
        'qpos': qpos,
        'timestamp': time.time(),
        'query_idx': 0
    }
    
    try:
        # 发送请求
        print(f"\n发送请求到服务器...")
        socket.send(pickle.dumps(request_data))
        
        # 接收响应
        print(f"等待服务器响应...")
        message = socket.recv()
        result = pickle.loads(message)
        
        print(f"✓ 收到服务器响应")
        return result, request_data
    except zmq.error.Again:
        print(f"❌ 接收超时 (5秒)")
        return None, None
    except Exception as e:
        print(f"❌ 传输失败: {e}")
        import traceback
        traceback.print_exc()
        return None, None

def test_response_format(result, request_data):
    """测试3: 响应数据格式"""
    print("\n" + "="*60)
    print("测试3: 响应数据格式")
    print("="*60)
    
    if 'error' in result:
        print(f"❌ 服务器返回错误: {result['error']}")
        return False
    
    # 检查必需字段
    required_fields = ['actions', 'timestamp', 'query_idx', 'inference_time_ms']
    print(f"\n检查必需字段:")
    for field in required_fields:
        if field in result:
            print(f"  ✓ {field}")
        else:
            print(f"  ❌ 缺少字段: {field}")
            return False
    
    # 检查actions格式
    actions = result['actions']
    print(f"\n检查actions数据:")
    print(f"  形状: {actions.shape}")
    print(f"  类型: {actions.dtype}")
    print(f"  值范围: [{actions.min():.6f}, {actions.max():.6f}]")
    print(f"  前3个动作第一维: {actions[:3, 0]}")
    
    # 验证形状
    if actions.shape == (30, 3):
        print(f"  ✓ 形状正确: (30, 3)")
    else:
        print(f"  ❌ 形状错误: 期望(30, 3)，实际{actions.shape}")
        return False
    
    # 验证数值
    if np.any(np.isnan(actions)):
        print(f"  ❌ 包含NaN值")
        return False
    if np.any(np.isinf(actions)):
        print(f"  ❌ 包含Inf值")
        return False
    print(f"  ✓ 数值正常（无NaN/Inf）")
    
    # 检查时间戳
    print(f"\n检查时间信息:")
    print(f"  推理时间: {result['inference_time_ms']:.2f}ms")
    print(f"  请求时间戳: {request_data['timestamp']:.3f}")
    print(f"  响应时间戳: {result['timestamp']:.3f}")
    print(f"  query_idx: {result['query_idx']}")
    
    if result['inference_time_ms'] < 100:
        print(f"  ✓ 推理时间优秀 (<100ms)")
    else:
        print(f"  ⚠️  推理时间较长 (>{result['inference_time_ms']:.2f}ms)")
    
    print(f"\n✓ 响应格式验证通过")
    return True

def test_performance(socket):
    """测试4: 性能测试"""
    print("\n" + "="*60)
    print("测试4: 性能测试 (50次请求)")
    print("="*60)
    
    # 准备测试数据
    tactile_left = np.random.randn(20, 20, 3).astype(np.float32)
    tactile_right = np.random.randn(20, 20, 3).astype(np.float32)
    qpos = np.random.randn(3).astype(np.float32)
    
    request_times = []
    inference_times = []
    
    print(f"\n执行50次推理请求...")
    for i in range(50):
        request_data = {
            'tactile_left': tactile_left,
            'tactile_right': tactile_right,
            'qpos': qpos,
            'timestamp': time.time(),
            'query_idx': i
        }
        
        try:
            # 测量往返时间
            start = time.time()
            socket.send(pickle.dumps(request_data))
            message = socket.recv()
            end = time.time()
            
            result = pickle.loads(message)
            
            request_times.append((end - start) * 1000)
            if 'inference_time_ms' in result:
                inference_times.append(result['inference_time_ms'])
            
            if (i + 1) % 10 == 0:
                print(f"  进度: {i+1}/50")
                
        except Exception as e:
            print(f"  ❌ 请求{i}失败: {e}")
            break
    
    if len(request_times) > 0:
        request_times = np.array(request_times)
        inference_times = np.array(inference_times)
        
        print(f"\n性能统计:")
        print(f"\n往返时间 (客户端→服务器→客户端):")
        print(f"  平均: {request_times.mean():.2f}ms")
        print(f"  标准差: {request_times.std():.2f}ms")
        print(f"  最小: {request_times.min():.2f}ms")
        print(f"  最大: {request_times.max():.2f}ms")
        
        print(f"\n服务器推理时间:")
        print(f"  平均: {inference_times.mean():.2f}ms")
        print(f"  标准差: {inference_times.std():.2f}ms")
        print(f"  最小: {inference_times.min():.2f}ms")
        print(f"  最大: {inference_times.max():.2f}ms")
        
        # 计算通信开销
        comm_overhead = request_times.mean() - inference_times.mean()
        print(f"\n通信开销: {comm_overhead:.2f}ms")
        
        # 频率分析
        total_time = request_times.mean()
        max_freq = 1000 / total_time
        print(f"\n理论最大频率: {max_freq:.1f}Hz")
        print(f"10Hz余量: {100 - total_time:.1f}ms")
        
        # 评级
        if total_time < 50:
            print(f"\n🎉 性能优秀：远超10Hz要求")
        elif total_time < 80:
            print(f"\n✓ 性能良好：满足10Hz要求")
        else:
            print(f"\n⚠️  性能警告：接近10Hz上限")
        
        return True
    else:
        print(f"❌ 性能测试失败")
        return False

def test_different_inputs(socket):
    """测试5: 不同输入数据"""
    print("\n" + "="*60)
    print("测试5: 不同输入数据测试")
    print("="*60)
    
    test_cases = [
        {
            'name': '零输入',
            'qpos': np.zeros(3, dtype=np.float32)
        },
        {
            'name': '大值输入',
            'qpos': np.array([1.0, -1.0, 0.5], dtype=np.float32)
        },
        {
            'name': '小值输入',
            'qpos': np.array([0.001, -0.002, 0.0005], dtype=np.float32)
        },
        {
            'name': '随机输入',
            'qpos': np.random.randn(3).astype(np.float32)
        }
    ]
    
    print(f"\n测试{len(test_cases)}种不同输入...")
    
    for i, case in enumerate(test_cases):
        print(f"\n  测试{i+1}: {case['name']}")
        print(f"    qpos: {case['qpos']}")
        
        request_data = {
            'tactile_left': np.random.randn(20, 20, 3).astype(np.float32),
            'tactile_right': np.random.randn(20, 20, 3).astype(np.float32),
            'qpos': case['qpos'],
            'timestamp': time.time(),
            'query_idx': i
        }
        
        try:
            socket.send(pickle.dumps(request_data))
            message = socket.recv()
            result = pickle.loads(message)
            
            if 'error' in result:
                print(f"    ❌ 服务器错误: {result['error']}")
                return False
            
            actions = result['actions']
            print(f"    ✓ 输出形状: {actions.shape}")
            print(f"    ✓ 值范围: [{actions.min():.6f}, {actions.max():.6f}]")
            
            if np.any(np.isnan(actions)) or np.any(np.isinf(actions)):
                print(f"    ❌ 输出包含异常值")
                return False
                
        except Exception as e:
            print(f"    ❌ 测试失败: {e}")
            return False
    
    print(f"\n✓ 所有输入测试通过")
    return True

def main():
    """主测试流程"""
    print("\n" + "="*60)
    print("ACT推理服务器客户端测试")
    print("="*60)
    print()
    
    # 测试1: 连接
    socket = test_server_connection()
    if socket is None:
        sys.exit(1)
    
    # 测试2: 数据传输
    result, request_data = test_data_transmission(socket)
    if result is None:
        socket.close()
        sys.exit(1)
    
    # 测试3: 响应格式
    if not test_response_format(result, request_data):
        socket.close()
        sys.exit(1)
    
    # 测试4: 性能
    if not test_performance(socket):
        socket.close()
        sys.exit(1)
    
    # 测试5: 不同输入
    if not test_different_inputs(socket):
        socket.close()
        sys.exit(1)
    
    # 关闭连接
    socket.close()
    
    print("\n" + "="*60)
    print("✅ 所有测试通过！服务器功能正常")
    print("="*60)

if __name__ == '__main__':
    main()
