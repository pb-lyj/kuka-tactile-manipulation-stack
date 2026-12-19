# ACT触觉策略部署指南

## 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│  ROS2环境 (Python 3.12, 系统Python)                          │
│                                                              │
│  传感器节点 → act_bridge → cartesian_controller → 硬件       │
│  (30-100Hz)    (10Hz)      (100Hz)              (200Hz)     │
└────────────────────┬────────────────────────────────────────┘
                     │ ZMQ (tcp://localhost:5555)
                     │ 延迟: <1ms
┌────────────────────┴────────────────────────────────────────┐
│  ACT环境 (Python 3.8, conda act_py38)                        │
│                                                              │
│  act_inference_server                                        │
│  - 加载模型 (dido_cnnae_policy_best.ckpt)                    │
│  - 推理速度: ~29ms                                           │
│  - 输出: chunk_size=30 (3秒轨迹)                            │
└─────────────────────────────────────────────────────────────┘
```

## 文件位置

### ACT环境 (Python 3.8)
```
TAC_ACT/
├── act_inference_server.py          # 推理服务器
├── start_act_server.sh               # 启动脚本
└── act-plus-plus/
    ├── deploy_policy.py
    ├── policy.py
    └── wandb/dido_cnnae_policy/files/
        ├── dido_cnnae_policy_best.ckpt  # 模型权重 (655MB)
        └── config.yaml                   # 配置文件
```

### ROS2环境 (Python 3.12)
```
src/haptic/
└── haptic/
    ├── act_bridge.py                 # 桥接节点
    ├── cartesian_controller.py       # 控制器
    └── ...
```

## 使用步骤

### 1. 启动ACT推理服务器

**Terminal 1:**
```bash
# 方法1: 使用启动脚本（推荐）
cd <PATH_TO_WORKSPACE>/inference_servers
./start_act_server.sh

# 方法2: 手动启动
conda activate act_py38
cd <PATH_TO_WORKSPACE>/inference_servers
python act_inference_server.py \
    --checkpoint act-plus-plus/wandb/dido_cnnae_policy/files/dido_cnnae_policy_best.ckpt \
    --config act-plus-plus/wandb/dido_cnnae_policy/files/config.yaml \
    --device cuda:0 \
    --port 5555
```

**预期输出:**
```
============================================================
ACT推理服务器初始化
============================================================
加载模型:
  Checkpoint: act-plus-plus/wandb/dido_cnnae_policy/files/dido_cnnae_policy_best.ckpt
  Config: act-plus-plus/wandb/dido_cnnae_policy/files/config.yaml
  Device: cuda:0

模型参数:
  Chunk size: 30
  State dim: 3
  Action dim: 3

✅ 服务器启动成功
   监听端口: tcp://*:5555
============================================================

等待ROS2桥接节点连接...
```

### 2. 启动机器人硬件和控制器

**Terminal 2:**
```bash
# 启动机器人（位置控制模式）
ros2 launch lbr_bringup hardware.launch.py \
    ctrl:=lbr_joint_position_command_controller \
    model:=iiwa14
```

**Terminal 3:**
```bash
# 启动pose_control
ros2 run lbr_demos_advanced_cpp pose_control --ros-args -r __ns:=/lbr
```

**Terminal 4:**
```bash
# 启动cartesian_controller
source install/setup.zsh
ros2 run haptic cartesian_controller
```

### 3. 启动触觉传感器

**Terminal 5:**
```bash
# 启动触觉传感器广播
ros2 launch src/haptic/launch/tac3d_broadcast.py
```

### 4. 启动ACT桥接节点

**Terminal 6:**
```bash
source install/setup.zsh
ros2 run haptic act_bridge
```

**预期输出:**
```
======================================================================
ACT桥接节点 - Temporal Ensemble模式
======================================================================
架构:
  传感器 → 缓冲区 → ZMQ → ACT服务器 → Chunk → Ensemble → /ab_action
======================================================================

[INFO] ACT桥接节点启动:
  服务器: tcp://localhost:5555
  控制频率: 10.0Hz
  Chunk大小: 30
  Ensemble: 启用 (窗口=10)

[INFO] ✅ 传感器数据已初始化

[INFO] 统计 [过去5秒]:
  推理: 10次, 平均: 29.2ms
  发布: 50次
  Chunk缓冲: 10/10
```

## 高级配置

### 修改控制参数

```bash
ros2 run haptic act_bridge --ros-args \
    -p act_server_address:=tcp://localhost:5555 \
    -p control_rate:=10.0 \          # 推理频率
    -p chunk_size:=30 \               # ACT输出长度
    -p temporal_ensemble:=true \      # 启用时序集成
    -p k_ensemble:=10                 # 集成窗口大小
```

### 调试模式

查看详细日志：
```bash
ros2 run haptic act_bridge --ros-args --log-level debug
```

### 性能监控

监控话题频率：
```bash
# 监控推理输出
ros2 topic hz /ab_action

# 监控传感器
ros2 topic hz /tactile_left
ros2 topic hz /tactile_right
ros2 topic hz /lbr/state/pose
```

## 完整启动顺序

按照以下顺序启动所有组件：

```bash
# 1. ACT推理服务器 (Terminal 1)
./TAC_ACT/start_act_server.sh

# 2. 机器人硬件 (Terminal 2)
ros2 launch lbr_bringup hardware.launch.py ctrl:=lbr_joint_position_command_controller model:=iiwa14

# 3. Pose control (Terminal 3)
ros2 run lbr_demos_advanced_cpp pose_control --ros-args -r __ns:=/lbr

# 4. Cartesian controller (Terminal 4)
ros2 run haptic cartesian_controller

# 5. 触觉传感器 (Terminal 5)
ros2 launch src/haptic/launch/tac3d_broadcast.py

# 6. ACT桥接节点 (Terminal 6)
ros2 run haptic act_bridge

# 7. 可选：可视化
ros2 run rviz2 rviz2
```

## 故障排除

### 1. ACT服务器连接失败

**错误:** `ZMQ通信错误: Connection refused`

**解决:**
- 检查ACT服务器是否启动
- 确认端口5555未被占用: `netstat -tulpn | grep 5555`
- 检查防火墙设置

### 2. 推理速度慢

**症状:** 平均推理时间 > 100ms

**解决:**
- 检查GPU可用性: `nvidia-smi`
- 降低控制频率: `-p control_rate:=5.0`
- 减小chunk_size: `-p chunk_size:=15`

### 3. 机器人不动

**检查列表:**
- [ ] SmartPAD是否在位置控制模式（不是阻抗模式）
- [ ] cartesian_controller是否收到/ab_action
- [ ] 查看日志: `ros2 topic echo /ab_action`
- [ ] 检查工作空间限制

### 4. 触觉数据缺失

**错误:** `传感器数据未初始化`

**解决:**
- 检查触觉传感器连接
- 确认话题发布: `ros2 topic list | grep tactile`
- 测试数据: `ros2 topic echo /tactile_left`

## 性能指标

基于实际测试：

| 指标 | 数值 | 说明 |
|------|------|------|
| ACT推理时间 | 28.84 ms | 平均值 |
| ZMQ通信延迟 | < 1 ms | 可忽略 |
| 控制频率 | 10 Hz | 可调 |
| 端到端延迟 | ~30-35 ms | 推理主导 |
| Chunk大小 | 30 | 预测3秒 |
| 动作发布频率 | 10 Hz | 与控制频率同步 |

## 参考资料

- ACT论文: https://arxiv.org/abs/2304.13705
- Mobile ALOHA: https://mobile-aloha.github.io/
- 项目仓库: https://github.com/MarkFzp/act-plus-plus
