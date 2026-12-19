# Policy ZMQ Inference Servers

Lightweight ZMQ inference servers that decouple Python policy environments (e.g., Python 3.8/3.10 conda envs for ACT or Diffusion Policy) from the ROS 2 Jazzy (Python 3.12) robot execution layer.

- `act_inference_server.py` ↔ `ros2 run haptic act_bridge`
- `dp_inference_server.py` ↔ `ros2 run haptic dp_bridge`
- `dp_f_inference_server.py` ↔ `ros2 run haptic dp_f_bridge`

> Note: Set `PYTHONPATH` to point to your policy repository (`generalizable_blind_insertion/policy` or `kuka-tactile-research-archive/policies/act/act-plus-plus`) and pass/configure your checkpoint path before starting a server.
