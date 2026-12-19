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

> Set `PYTHONPATH` to point to your policy repository (`generalizable_blind_insertion/policy` or `kuka-tactile-research-archive/policies/act/act-plus-plus`) and configure your checkpoint path before starting a server.
