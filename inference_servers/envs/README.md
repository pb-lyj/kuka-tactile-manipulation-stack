# Python Environments for ZMQ Policy Deployment

Because ROS 2 Jazzy runs on **system Python 3.12** while policy inference checkpoints require isolated PyTorch versions, this stack separates the robot execution side and policy inference side over **ZeroMQ (ZMQ)**:

| Role | Python | Requirements File | Key Versions |
| :--- | :--- | :--- | :--- |
| **ROS 2 Execution & ZMQ Client** (`act_bridge`, `dp_bridge`, `dp_f_bridge`) | System Python 3.12 (Ubuntu 24.04 / ROS 2 Jazzy) | [`requirements_ros2_bridge.txt`](./requirements_ros2_bridge.txt) | `pyzmq==24.0.1`, `numpy==1.26.4`, `ruamel.yaml==0.17.21` |
| **ACT ZMQ Server** (`act_inference_server.py`) | Conda Python 3.8 (`act_py38`) | [`requirements_act_py38.txt`](./requirements_act_py38.txt) | `torch==1.13.1`, `torchvision==0.14.1`, `pyzmq==27.1.0`, `numpy==1.24.4` |
| **DP / DP-Force ZMQ Server** (`dp_inference_server.py`, `dp_f_inference_server.py`) | Conda Python 3.11 (`dp_py311`) | [`requirements_dp_py311.txt`](./requirements_dp_py311.txt) | `torch==2.9.1`, `diffusers==0.36.0`, `hydra-core==1.3.2`, `zarr==3.1.5`, `pyzmq==27.1.0` |

## Setup Commands

### 1. ACT Inference Environment (`act_py38`)
```bash
conda create -n act_py38 python=3.8 -y
conda activate act_py38
pip install -r inference_servers/envs/requirements_act_py38.txt
# Install DETR from your local checkout of kuka-tactile-research-archive:
pip install -e /path/to/kuka-tactile-research-archive/policies/act/act-plus-plus/detr
```

### 2. Diffusion Policy Inference Environment (`dp_py311`)
```bash
conda create -n dp_py311 python=3.11 -y
conda activate dp_py311
pip install -r inference_servers/envs/requirements_dp_py311.txt
# Install diffusion_policy from your local checkout of generalizable_blind_insertion:
pip install -e /path/to/generalizable_blind_insertion/policy
```

### 3. ROS 2 Bridge Environment (System Python 3.12)
```bash
pip install --break-system-packages -r inference_servers/envs/requirements_ros2_bridge.txt
```
