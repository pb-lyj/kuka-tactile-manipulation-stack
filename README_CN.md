# KUKA 触觉操作执行层（ROS 2）

面向 **KUKA LBR iiwa14 + 双 Tac3D 触觉传感器 + Backyard E140 夹爪** 的精炼、可移植 ROS 2 驱动与控制工作区，专注于真机驱动、触觉广播、多模态数据采集、笛卡尔控制与策略桥接。

> 模型训练与表征研究代码已完全解耦：
> - 论文公开仓（Diffusion Policy + 触觉表征）：`pb-lyj/generalizable_blind_insertion`
> - 私有研究归档仓（AE、Prototype-STN、VQ-VAE/MAE/BYOL、ACT、LSTM/MLP、APT）：`pb-lyj/kuka-tactile-research-archive`

## 目录结构

- `deps/`：`kuka_deps.repos`（`vcstool` 锁定上游 KUKA FRI/LBR 版本）与本地导纳控制调参补丁 `patches/lbr_fri_ros2_stack.patch`（含重力偏置、增益与 200Hz 更新频率）。
- `src/haptic/`：Tac3D ROS2 发布节点、数据记录器、笛卡尔安全控制器、ACT/DP/LSTM 桥接节点（仅保留推理必需的轻量模型定义，无训练脚本与大权重）。
- `src/Backyard_E140_ros2/`：E140 夹爪驱动包。
- `src/data_recorder/`、`src/manager_launch/`、`src/tutorial_interfaces/`：数据录制、启动编排与自定义消息接口。
- `src/Tac3D-SDK-v3.3.0/`：仅含开源客户端 API 与脱敏配置模板；闭源 `Tac3D` 二进制与硬件标定文件请按 [Tac3D-Core/README.md](src/Tac3D-SDK-v3.3.0/Tac3D-Core/README.md) 本地放置。
- `inference_servers/`：ZMQ 策略推理服务端，用于跨 Python 环境对接 ACT / Diffusion Policy。
- `docs/`：ACT 与 DP 桥接联调文档。

## 快速部署（Ubuntu 24.04 + ROS 2 Jazzy）

```bash
# 1. 递归克隆仓库（自动拉取锁定版本的 src/fri、src/lbr_fri_idl、src/lbr_fri_ros2_stack 子模块）
git clone --recurse-submodules https://github.com/pb-lyj/kuka-tactile-manipulation-stack.git
cd kuka-tactile-manipulation-stack

# 应用本地导纳控制与 200Hz 控制频率补丁
bash deps/setup_deps.sh

# 2. 按 src/Tac3D-SDK-v3.3.0/Tac3D-Core/README.md 放入本地 Tac3D 可执行文件与传感器标定目录

# 3. 编译工作区
colcon build --symlink-install
source install/setup.bash
```
