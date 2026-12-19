#!/usr/bin/env python3
"""
DP合力推理服务器 - Python 3.11环境
通过ZMQ接收合力传感器数据，返回动作序列

运行方式:
    conda activate dp_py311
    cd <PATH_TO_WORKSPACE>/inference_servers
    python dp_f_inference_server.py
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
MODEL_PATH = PROJECT_ROOT / "checkpoints/dp_f"
CHECKPOINT_PATH = Path(os.environ.get("DP_FORCE_CHECKPOINT", MODEL_PATH / "latest.ckpt")).expanduser().resolve()
DEVICE = "cuda:0"

# 服务器配置
ZMQ_PORT = 5557  # 使用不同端口避免冲突
SAVE = True  # 是否保存推理数据到log目录

# ============================================================================
# 环境检查
# ============================================================================
def check_environment():
    """检查运行环境"""
    print("="*60)
    print("环境检查")
    print("="*60)
    
    
    # 检查checkpoint文件
    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(f"❌ Checkpoint不存在: {CHECKPOINT_PATH}")
    print(f"✓ Checkpoint: {CHECKPOINT_PATH.name} ({CHECKPOINT_PATH.stat().st_size/1024/1024:.1f}MB)")
    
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
# 导入DP模块
# ============================================================================
# 添加DP路径
VARIANT = "force"
RUNTIME = PROJECT_ROOT / "runtime"
sys.path[:0] = [str(RUNTIME / VARIANT), str(RUNTIME / "base")]

from deploy_policy import get_lowdim_model, encode_force_obs


class DPForceInferenceServer:
    """DP合力推理服务器"""
    
    def __init__(self):
        """初始化推理服务器"""
        print("="*60)
        print("DP合力推理服务器初始化")
        print("="*60)
        
        # 加载模型
        print(f"\n加载模型:")
        print(f"  Checkpoint: {CHECKPOINT_PATH}")
        print(f"  Device: {DEVICE}")
        print()
        
        self.model = get_lowdim_model(
            checkpoint_path=str(CHECKPOINT_PATH),
            device=DEVICE
        )
        
        self.n_obs_steps = self.model.n_obs_steps
        self.n_action_steps = self.model.n_action_steps
        
        print(f"\n模型参数:")
        print(f"  n_obs_steps: {self.n_obs_steps}")
        print(f"  n_action_steps: {self.n_action_steps}")
        
        # ZMQ服务器
        context = zmq.Context()
        self.socket = context.socket(zmq.REP)
        self.socket.bind(f"tcp://127.0.0.1:{ZMQ_PORT}")
        
        print(f"\n✅ 服务器启动成功")
        print(f"   监听端口: tcp://127.0.0.1:{ZMQ_PORT}")
        print("="*60)
        
        # 日志目录（如果启用保存）
        if SAVE:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.log_dir = PROJECT_ROOT / "log" / f"force_{timestamp}"
            self.log_dir.mkdir(parents=True, exist_ok=True)
            print(f"\n📁 数据记录已启用")
            print(f"   日志目录: {self.log_dir}")
            print("="*60)
        else:
            self.log_dir = None
        
        # 统计
        self.request_count = 0
        self.inference_times = []
    
    def process_request(self, data):
        """
        处理推理请求（无状态）
        
        Args:
            data: dict with keys:
                - force_left_seq: (n_obs_steps, 3) np.float32 - 左手合力序列 [[fx,fy,fz], ...]
                - force_right_seq: (n_obs_steps, 3) np.float32 - 右手合力序列
        
        Returns:
            dict with keys:
                - actions: (n_action_steps, action_dim) np.ndarray
                - inference_time_ms: float
        """
        try:
            # 提取3帧合力数据
            force_left_seq = data['force_left_seq']  # (3, 3)
            force_right_seq = data['force_right_seq']  # (3, 3)
            
            # 重置观测队列
            self.model.reset_obs()
            
            # 逐帧编码并添加到观测队列
            for i in range(self.n_obs_steps):
                obs = encode_force_obs(
                    force_left_seq[i],   # (3,) [fx, fy, fz]
                    force_right_seq[i]   # (3,) [fx, fy, fz]
                )
                # obs: (6,) [fx_l, fy_l, fz_l, fx_r, fy_r, fz_r]
                self.model.update_obs(obs)
            
            # 推理（不传参数，使用内部队列）
            start_time = time.time()
            actions = self.model.get_action()
            inference_time = time.time() - start_time
            self.inference_times.append(inference_time * 1000)
            
            # # ⚠️ 临时修改：将所有动作的z坐标设为0 (假设动作格式为 [x, y, z, ...])
            actions[:, 2] = 0.0  # 第3列（索引2）是z坐标
            
            # 保存数据（如果启用）
            if self.log_dir is not None:
                self._save_data(force_left_seq, force_right_seq, actions)
            
            return {
                'actions': actions,
                'inference_time_ms': inference_time * 1000
            }
            
        except Exception as e:
            import traceback
            error_msg = f"推理错误: {e}\n{traceback.format_exc()}"
            print(error_msg)
            return {'error': error_msg}
    
    def _save_data(self, force_left_seq, force_right_seq, actions):
        """
        保存推理数据到文件
        
        Args:
            force_left_seq: (n_obs_steps, 3) 左手合力序列
            force_right_seq: (n_obs_steps, 3) 右手合力序列
            actions: (n_action_steps, action_dim) 动作序列
        """
        try:
            # 创建请求文件夹
            request_dir = self.log_dir / f"request_{self.request_count}"
            request_dir.mkdir(exist_ok=True)
            
            # 保存合力数据：(n_obs_steps, 3) -> 展平为 (3*n_obs_steps,) 每行一个值
            force_left_flat = force_left_seq.flatten()  # 按时间顺序展平
            force_right_flat = force_right_seq.flatten()
            
            np.savetxt(request_dir / "force_left.txt", force_left_flat, fmt='%.6f')
            np.savetxt(request_dir / "force_right.txt", force_right_flat, fmt='%.6f')
            
            # 保存动作数据：(n_action_steps, action_dim) -> 展平为 (action_dim*n_action_steps,) 每行一个值
            actions_flat = actions.flatten()  # 按时间顺序展平
            np.savetxt(request_dir / "actions.txt", actions_flat, fmt='%.6f')
            
            # 也保存原始形状的数据（可选，方便可视化）
            np.save(request_dir / "force_left_seq.npy", force_left_seq)
            np.save(request_dir / "force_right_seq.npy", force_right_seq)
            np.save(request_dir / "actions.npy", actions)
            
        except Exception as e:
            print(f"⚠️  保存数据失败: {e}")

    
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
                
                # 定期打印统计信息（每5秒）
                if time.time() - last_stats_time > 5.0:
                    if len(self.inference_times) > 0:
                        avg_time = np.mean(self.inference_times[-100:])
                        max_time = np.max(self.inference_times[-100:])
                        print(f"[统计] 请求数: {self.request_count}, "
                                f"推理次数: {len(self.inference_times)}, "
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
            print(f"推理次数: {len(self.inference_times)}")
            print(f"平均推理时间: {np.mean(self.inference_times):.2f}ms")
            print(f"最大推理时间: {np.max(self.inference_times):.2f}ms")
            print(f"最小推理时间: {np.min(self.inference_times):.2f}ms")
            print("="*60)


def main():
    """主函数"""
    print("\n" + "="*60)
    print("DP合力策略推理服务器")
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
        server = DPForceInferenceServer()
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
