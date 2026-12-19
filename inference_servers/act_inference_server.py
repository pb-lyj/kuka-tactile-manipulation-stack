#!/usr/bin/env python3
"""
ACT推理服务器 - Python 3.8环境
通过ZMQ接收传感器数据，返回动作序列

运行方式:
    conda activate act_py38
    cd <PATH_TO_WORKSPACE>/inference_servers
    python act_inference_server.py
"""

import zmq
import numpy as np
import pickle
import sys
import os
import time
from pathlib import Path

# ============================================================================
# 配置参数（静态配置，无需命令行参数）
# ============================================================================
PROJECT_ROOT = Path(__file__).resolve().parent
MODEL_PATH = PROJECT_ROOT / "checkpoints/act"
CHECKPOINT_PATH = Path(os.environ.get("ACT_CHECKPOINT", MODEL_PATH / "latest.ckpt")).expanduser().resolve()
CONFIG_PATH = Path(os.environ.get("ACT_CONFIG", CHECKPOINT_PATH.with_name("config.yaml"))).expanduser().resolve()
DEVICE = "cuda:0"

# 服务器配置
ZMQ_PORT = 5555

# ============================================================================
# 环境检查
# ============================================================================
def check_environment():
    """检查运行环境"""
    print("="*60)
    print("环境检查")
    print("="*60)
    
    # 检查Python版本
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"Python版本: {python_version}")
    if not python_version.startswith("3.8"):
        print("⚠️  警告: 推荐使用Python 3.8")
    
    # 检查checkpoint文件
    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(f"❌ Checkpoint不存在: {CHECKPOINT_PATH}")
    print(f"✓ Checkpoint: {CHECKPOINT_PATH.name} ({CHECKPOINT_PATH.stat().st_size/1024/1024:.1f}MB)")
    
    # 检查配置文件
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"❌ Config不存在: {CONFIG_PATH}")
    print(f"✓ Config: {CONFIG_PATH.name}")
    
    # 检查CUDA
    try:
        import torch
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            print(f"✓ GPU: {gpu_name}")
        else:
            print("⚠️  警告: CUDA不可用，将使用CPU")
    except ImportError:
        print("⚠️  警告: PyTorch未安装")
    
    print("="*60)
    print()

# ============================================================================
# 导入ACT模块
# ============================================================================
# 添加ACT路径
VARIANT = "act"
RUNTIME = PROJECT_ROOT / "runtime"
sys.path[:0] = [str(RUNTIME / VARIANT), str(RUNTIME / "base")]


from deploy_policy import get_model, encode_tactile_obs, reset_model


class ACTInferenceServer:
    """ACT推理服务器"""
    
    def __init__(self):
        """初始化推理服务器"""
        print("="*60)
        print("ACT推理服务器初始化")
        print("="*60)
        
        # 加载模型
        print(f"\n加载模型:")
        print(f"  Checkpoint: {CHECKPOINT_PATH}")
        print(f"  Config: {CONFIG_PATH}")
        print(f"  Device: {DEVICE}")
        print()
        
        self.model = get_model(
            checkpoint_path=str(CHECKPOINT_PATH),
            config_path=str(CONFIG_PATH),
            device=DEVICE,
            temporal_agg=False  # 不使用temporal ensemble（由桥接节点处理）
        )
        
        self.chunk_size = self.model.chunk_size
        self.state_dim = self.model.state_dim
        self.action_dim = self.model.action_dim
        
        print(f"\n模型参数:")
        print(f"  Chunk size: {self.chunk_size}")
        print(f"  State dim: {self.state_dim}")
        print(f"  Action dim: {self.action_dim}")
        
        # ZMQ服务器
        context = zmq.Context()
        self.socket = context.socket(zmq.REP)
        self.socket.bind(f"tcp://127.0.0.1:{ZMQ_PORT}")
        
        print(f"\n✅ 服务器启动成功")
        print(f"   监听端口: tcp://127.0.0.1:{ZMQ_PORT}")
        print("="*60)
        
        # 统计
        self.request_count = 0
        self.inference_times = []
    
    def process_request(self, data):
        """
        处理推理请求
        
        Args:
            data: dict with keys:
                - tactile_left: (20, 20, 3) np.float32
                - tactile_right: (20, 20, 3) np.float32
                - qpos: (state_dim,) np.float32
                - timestamp: float
                - query_idx: int (可选)
        
        Returns:
            dict with keys:
                - actions: (chunk_size, action_dim) np.ndarray
                - timestamp: float
                - query_idx: int
        """
        try:
            # 提取数据
            tactile_left = data['tactile_left']
            tactile_right = data['tactile_right']
            qpos = data['qpos']
            timestamp = data.get('timestamp', time.time())
            query_idx = data.get('query_idx', self.request_count)
            
            # 编码观测
            obs = encode_tactile_obs(tactile_left, tactile_right, qpos)
            
            # 推理
            start_time = time.time()
            
            image_dict = {
                "forces_l": obs["forces_l"], 
                "forces_r": obs["forces_r"]
            }
            
            # 直接获取完整的动作序列（temporal_agg=False时返回chunk_size个动作）
            actions = self.model.get_action(obs['qpos'], image_dict)  # (chunk_size, action_dim)
            
            inference_time = time.time() - start_time
            self.inference_times.append(inference_time * 1000)
            
            return {
                'actions': actions,
                'timestamp': timestamp,
                'query_idx': query_idx,
                'inference_time_ms': inference_time * 1000
            }
            
        except Exception as e:
            import traceback
            error_msg = f"推理错误: {e}\n{traceback.format_exc()}"
            print(error_msg)
            return {'error': error_msg}
    
    def run(self):
        """运行服务器主循环"""
        print("\n等待ROS2桥接节点连接...\n")
        
        last_stats_time = time.time()
        
        while True:
            try:
                # 接收请求
                message = self.socket.recv()
                data = pickle.loads(message)
                
                # 处理推理
                result = self.process_request(data)
                
                # 返回结果
                self.socket.send(pickle.dumps(result))
                
                self.request_count += 1
                
                # 定期打印统计信息（每10秒）
                if time.time() - last_stats_time > 10.0:
                    if len(self.inference_times) > 0:
                        avg_time = np.mean(self.inference_times[-100:])
                        max_time = np.max(self.inference_times[-100:])
                        print(f"[统计] 请求数: {self.request_count}, "
                              f"平均推理: {avg_time:.1f}ms, "
                              f"最大: {max_time:.1f}ms")
                    last_stats_time = time.time()
                
            except KeyboardInterrupt:
                print("\n\n收到停止信号，关闭服务器...")
                break
            except Exception as e:
                print(f"错误: {e}")
                error_result = {'error': str(e)}
                try:
                    self.socket.send(pickle.dumps(error_result))
                except:
                    pass
        
        # 打印最终统计
        if len(self.inference_times) > 0:
            print("\n" + "="*60)
            print("服务器统计")
            print("="*60)
            print(f"总请求数: {self.request_count}")
            print(f"平均推理时间: {np.mean(self.inference_times):.2f}ms")
            print(f"最大推理时间: {np.max(self.inference_times):.2f}ms")
            print(f"最小推理时间: {np.min(self.inference_times):.2f}ms")
            print("="*60)


def main():
    """主函数"""
    print("\n" + "="*60)
    print("ACT触觉策略推理服务器")
    print("="*60)
    print()
    
    # 环境检查
    try:
        check_environment()
    except Exception as e:
        print(f"❌ 环境检查失败: {e}")
        sys.exit(1)
    
    # 创建并运行服务器
    try:
        server = ACTInferenceServer()
        server.run()
    except KeyboardInterrupt:
        print("\n\n👋 服务器已停止")
    except Exception as e:
        print(f"\n❌ 服务器错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
