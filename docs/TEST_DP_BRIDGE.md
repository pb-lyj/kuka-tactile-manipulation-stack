# DP部署测试指南

## 系统架构

```
传感器 (30Hz)
    ↓
DP Bridge (ROS2, Python 3.12)
    - 10Hz采样触觉数据
    - 累积3帧历史观测
    - ZMQ客户端
    ↓
ZMQ (tcp://localhost:5556)
    ↓
DP Server (Python 3.11, conda dp_py311)
    - 加载Diffusion Policy模型
    - 观测队列管理
    - 推理生成8步动作序列
    ↓
ZMQ返回
    ↓
DP Bridge
    - 动作队列管理
    - 10Hz发布动作到/ab_action
    ↓
Cartesian Controller
    - 插值控制
    - 发送到机器人
```

## DP特点

- **观测需求**: 3帧历史观测 (n_obs_steps=3)
- **动作输出**: 8步动作序列 (n_action_steps=8)
- **推理频率**: 每8步推理一次 (约1.25Hz)
- **控制频率**: 10Hz
- **输入**: 左右触觉传感器 (20x20x3)
- **输出**: 绝对位姿 [x, y, z]

## 测试步骤

### 1. 准备工作

创建DP Python环境:
```bash
cd ~/robot_space_2/ros2_driver_layer/TAC_ACT/dp_tactile
conda env create -f environment_simple.yml
# 等待安装完成（可能需要5-10分钟）

# 激活环境并测试
conda activate dp_py311
python -c "import torch; print(f'PyTorch: {torch.__version__}, CUDA: {torch.cuda.is_available()}')"
```

确认文件存在:
```bash
# DP模型checkpoint
ls ~/robot_space_2/ros2_driver_layer/TAC_ACT/dp_tactile/data/outputs/best_model.ckpt

# DP服务器
ls ~/robot_space_2/ros2_driver_layer/TAC_ACT/dp_inference_server.py

# DP桥接节点
ls ~/robot_space_2/ros2_driver_layer/src/haptic/haptic/dp_bridge.py
```

### 2. 编译ROS2包

```bash
cd ~/robot_space_2/ros2_driver_layer
colcon build --packages-select haptic --symlink-install
source install/setup.bash
```

### 3. 三终端测试流程

#### Terminal 1: DP推理服务器
```bash
cd ~/robot_space_2/ros2_driver_layer/TAC_ACT
bash test_dp_server.sh

# 或手动启动:
# conda activate dp_py311
# python dp_inference_server.py
```

**预期输出**:
```
============================================================
DP触觉策略推理服务器
============================================================
环境检查
✓ Checkpoint: best_model.ckpt (XXX.XMB)
✓ GPU: NVIDIA GeForce GTX 1650 Ti
============================================================
DP推理服务器初始化
模型参数:
  n_obs_steps: 3
  n_action_steps: 8

✅ 服务器启动成功
   监听端口: tcp://*:5556
============================================================
等待ROS2桥接节点连接...
```

#### Terminal 2: 模拟数据发布器（测试阶段）
```bash
cd ~/robot_space_2/ros2_driver_layer
source install/setup.bash
ros2 run haptic mock_data
```

**或使用真实传感器**:
```bash
# 启动tac3d节点
ros2 launch haptic tac3d_broadcast.py

# 确认机器人位姿话题
ros2 topic echo /lbr/state/pose
```

#### Terminal 3: DP桥接节点
```bash
cd ~/robot_space_2/ros2_driver_layer
bash test_dp_bridge.sh

# 或手动启动:
# source install/setup.bash
# ros2 run haptic dp_bridge
```

**预期输出**:
```
======================================================================
DP桥接节点
======================================================================
架构:
  传感器 → 缓冲区 (10Hz采样) → ZMQ → DP服务器 → 动作队列 → /ab_action
======================================================================

[INFO] [dp_bridge_node]: DP桥接节点启动:
  服务器: tcp://localhost:5556
  控制频率: 10.0Hz
  n_obs_steps: 3
  n_action_steps: 8

[INFO] [dp_bridge_node]: ✅ 传感器数据已初始化
[INFO] [dp_bridge_node]: ✅ 观测队列准备完成 (3帧)

[INFO] [dp_bridge_node]: 统计 [过去5秒]:
  推理: 1次, 平均: XXms
  发布: 8次
  动作队列: 8/8
```

### 4. 验证系统运行

#### 检查话题发布
```bash
# 查看所有话题
ros2 topic list

# 应该包含:
# /forces_l
# /forces_r
# /lbr/state/pose
# /ab_action

# 查看动作发布频率（应为~10Hz）
ros2 topic hz /ab_action

# 查看动作内容
ros2 topic echo /ab_action
```

#### 预期行为
1. **初始化阶段** (0-0.3秒):
   - 收集3帧观测数据
   - 不发布动作
   
2. **推理阶段** (0.3秒):
   - DP服务器推理
   - 生成8步动作序列
   
3. **执行阶段** (0.3-1.1秒):
   - 以10Hz发布8个动作
   - 每个动作持续0.1秒
   
4. **循环**:
   - 第8个动作执行后，立即开始新推理
   - 无缝衔接下一个8步序列

## 性能指标

- **推理延迟**: 预期 30-50ms
- **ZMQ通信**: 预期 <2ms
- **总延迟**: 推理 + 通信 < 60ms
- **控制频率**: 10Hz (100ms周期)
- **推理频率**: ~1.25Hz (每8步推理一次)

## 调试命令

```bash
# 检查DP服务器端口
nc -zv localhost 5556

# 监控推理统计
# 在Terminal 1查看DP服务器输出

# 查看ROS2节点
ros2 node list
ros2 node info /dp_bridge_node

# 查看话题统计
ros2 topic hz /ab_action
ros2 topic bw /ab_action

# 查看日志
ros2 run haptic dp_bridge --ros-args --log-level debug
```

## 常见问题

### 1. 服务器无法启动
```bash
# 检查环境是否创建
conda env list | grep dp_py311

# 如果不存在，创建环境
cd ~/robot_space_2/ros2_driver_layer/TAC_ACT/dp_tactile
conda env create -f environment_simple.yml

# 检查checkpoint路径
ls ~/robot_space_2/ros2_driver_layer/TAC_ACT/dp_tactile/data/outputs/best_model.ckpt

# 测试环境
conda activate dp_py311
python -c "import torch; print(torch.__version__)"
python ~/robot_space_2/ros2_driver_layer/TAC_ACT/test_dp_import.py
```

### 2. 桥接节点连接失败
```bash
# 确认服务器运行
nc -zv localhost 5556

# 检查端口占用
lsof -i:5556
```

### 3. 观测队列未初始化
```bash
# 检查传感器话题
ros2 topic hz /forces_l
ros2 topic hz /forces_r

# 检查数据格式
ros2 topic echo /forces_l --once
```

### 4. 动作不发布
- 检查Terminal 1 (DP服务器): 是否有推理请求日志
- 检查Terminal 3 (DP桥接): 是否显示"观测队列准备完成"
- 查看动作队列统计: "动作队列: X/8"

## 与ACT的区别

| 特性 | ACT | DP |
|------|-----|-----|
| 观测需求 | 无历史 | 3帧历史 |
| 推理模式 | Temporal Ensemble (k=10) | 观测队列 + 动作序列 |
| 输出类型 | Delta增量 | 绝对位姿 |
| Chunk大小 | 30 | 8 |
| 推理频率 | ~10Hz | ~1.25Hz |
| 动作计算 | delta + current_pose | 直接使用 |
| ZMQ端口 | 5555 | 5556 |

## 硬件集成

完成测试后，连接真实系统:

1. **停止模拟数据**: Ctrl+C停止Terminal 2的mock_data
2. **启动传感器**: `ros2 launch haptic tac3d_broadcast.py`
3. **启动机器人**: 确保`/lbr/state/pose`发布
4. **启动控制器**: `ros2 run haptic cartesian_controller`
5. **验证**: DP Bridge的`/ab_action` → Cartesian Controller → Robot

## 性能优化

如果推理速度不够:
- 检查GPU是否被占用
- 调整batch size（在dp_model.py中）
- 考虑使用TensorRT加速
- 监控CUDA内存使用

## 文件清单

```
TAC_ACT/
├── dp_inference_server.py        # DP推理服务器（Python 3.8）
├── test_dp_server.sh             # 服务器启动脚本
└── dp_tactile/
    ├── deploy_policy.py          # 部署接口
    ├── dp_model.py               # DP模型
    ├── eval_policy_real.py       # 原始推理脚本（参考）
    └── data/outputs/
        └── best_model.ckpt       # 模型权重

src/haptic/haptic/
├── dp_bridge.py                  # DP桥接节点（ROS2, Python 3.12）
└── mock_data_publisher.py        # 模拟数据发布器

test_dp_bridge.sh                 # 桥接节点启动脚本
TEST_DP_BRIDGE.md                 # 本文档
```
