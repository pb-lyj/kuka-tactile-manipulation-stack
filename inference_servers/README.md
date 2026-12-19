# Policy ZMQ Inference Servers

Lightweight ZMQ inference servers that decouple Conda policy environments (`act_py38` / `dp_py311`) from the ROS 2 Jazzy (Python 3.12) robot execution layer.

## Environment Setup
See [`envs/README.md`](./envs/README.md) for the exact Python requirements of all 3 environments:
- [`envs/requirements_act_py38.txt`](./envs/requirements_act_py38.txt) — ACT server (Python 3.8, PyTorch 1.13.1, PyZMQ)
- [`envs/requirements_dp_py311.txt`](./envs/requirements_dp_py311.txt) — Diffusion Policy server (Python 3.11, PyTorch 2.9.1, Diffusers, PyZMQ)
- [`envs/requirements_ros2_bridge.txt`](./envs/requirements_ros2_bridge.txt) — ROS 2 Jazzy client side (Python 3.12, PyZMQ)

## Server ↔ ROS 2 Bridge Mapping
- `act_inference_server.py` (`act_py38`) ↔ `ros2 run haptic act_bridge`
- `dp_inference_server.py` (`dp_py311`) ↔ `ros2 run haptic dp_bridge`
- `dp_f_inference_server.py` (`dp_py311`) ↔ `ros2 run haptic dp_f_bridge`

## 独立启动

从执行仓库根目录运行。按 [环境说明](envs/README.md) 分别创建 ACT 和 DP 环境。runtime/ 内含 ACT、DETR、DP 和各策略适配器，保留各自 LICENSE。无需设置 PYTHONPATH 或克隆其他项目。使用干净的环境，避免同名 diffusion_policy 包覆盖本地模块。

| 服务 | 环境变量 | 默认文件（相对 inference_servers） | 本机端口 |
|---|---|---|---|
| ACT | ACT_CHECKPOINT、ACT_CONFIG | checkpoints/act/latest.ckpt、同目录 config.yaml | 5555 |
| DP 图像 | DP_CHECKPOINT、DP_VARIANT | checkpoints/dp/latest.ckpt | 5556 |
| DP 合力 | DP_FORCE_CHECKPOINT | checkpoints/dp_f/latest.ckpt | 5557 |

```bash
conda activate act_py38
ACT_CHECKPOINT=/models/act/best.ckpt ACT_CONFIG=/models/act/config.yaml python inference_servers/act_inference_server.py

conda activate dp_py311
DP_VARIANT=cnnae DP_CHECKPOINT=/models/image/latest.ckpt python inference_servers/dp_inference_server.py
DP_FORCE_CHECKPOINT=/models/force/latest.ckpt python inference_servers/dp_f_inference_server.py
```

每次选择一条服务命令，多个服务分终端运行。ResNet 权重使用 DP_VARIANT=resnet。ACT 配置应包含训练时的 policy_config 和归一化统计。仅加载可信权重，按训练配置提供编码器文件，使用具备 CUDA 的环境。服务只绑定 127.0.0.1。可在对应环境中先执行以下导入检查，不加载权重、不启动机器人。

```bash
cd inference_servers
# ACT 环境
python -c "import act_inference_server"
# DP 环境，分别使用独立进程
python -c "import dp_inference_server"
DP_VARIANT=resnet python -c "import dp_inference_server"
python -c "import dp_f_inference_server"
```
