# KUKA Tactile Manipulation Stack (ROS 2)

Portable ROS 2 execution, sensing, data-recording, and policy-bridging workspace for **KUKA LBR iiwa14 + Dual Tac3D Tactile Sensors + Backyard E140 Gripper**.

> Looking for tactile representation learning, policy training, or paper code?
> - Public paper repo (Diffusion Policy + Tactile Representation): `pb-lyj/generalizable_blind_insertion`
> - Private research/training archive (AE, Prototype-STN, VQ-VAE/MAE/BYOL, ACT, LSTM/MLP, APT): `pb-lyj/kuka-tactile-research-archive`

## Standalone deployment

See [server setup and import checks](inference_servers/README.md). ACT, DETR and tactile DP code ships locally. Supply trusted weights, calibration and vendor binaries separately. The pinned LBR revision is from Humble. Verify the Jazzy build before hardware use.

Removed stale execute and admittance_with_zero_reset registrations. teach_prepare.py uses the LBR admittance_control executable and haptic reset. This does not implement the historical reset_zero service. Check installed commands with `ros2 pkg executables haptic`.

## Workspace Structure

```text
kuka-tactile-manipulation-stack/
├── deps/
│   ├── kuka_deps.repos              # Pinned upstream KUKA FRI / LBR ROS 2 repos (vcstool)
│   ├── patches/
│   │   └── lbr_fri_ros2_stack.patch # Admittance controller tuning (bias, gains, 200Hz rate)
│   └── setup_deps.sh                # One-command dependency import & patch script
├── docs/                            # Bridge testing guides (ACT / Diffusion Policy)
├── inference_servers/               # ZMQ inference servers bridging Conda policy envs to ROS 2
└── src/
    ├── haptic/                      # Core ROS 2 tactile nodes, recorders, controllers & bridges
    ├── Backyard_E140_ros2/          # E140 parallel gripper ROS 2 driver
    ├── data_recorder/               # Multi-topic synchronized data recorder
    ├── manager_launch/              # Unified workspace launch orchestration
    ├── tutorial_interfaces/         # Custom ROS 2 message definitions
    └── Tac3D-SDK-v3.3.0/            # Tac3D client API + config templates (binary/calib local)
```

## Quick Start (Ubuntu 24.04 + ROS 2 Jazzy)

### 1. Clone With Submodules & Apply Local Admittance Patch
`src/fri`, `src/lbr_fri_idl`, and `src/lbr_fri_ros2_stack` are pinned directly as Git submodules:
```bash
git clone --recurse-submodules https://github.com/pb-lyj/kuka-tactile-manipulation-stack.git
cd kuka-tactile-manipulation-stack
bash deps/setup_deps.sh   # initializes submodules (if omitted) & applies deps/patches/lbr_fri_ros2_stack.patch
```

### 2. Install Local Tac3D Binary & Sensor Calibration
Follow [src/Tac3D-SDK-v3.3.0/Tac3D-Core/README.md](src/Tac3D-SDK-v3.3.0/Tac3D-Core/README.md) to place your vendor-provided `Tac3D` executable and sensor calibration folders (`config/<SENSOR_SN>/`).

### 3. Build Workspace
```bash
colcon build --symlink-install
source install/setup.bash
```

### 4. Launch Hardware & Policy Bridges
- **Sensors only**:
  ```bash
  export TAC3D_CORE_DIR=$(pwd)/src/Tac3D-SDK-v3.3.0/Tac3D-Core
  ros2 launch haptic tac3d_broadcast.py left_sn:=<LEFT_SN> right_sn:=<RIGHT_SN>
  ```
- **Teleop / Teaching Preparation**:
  ```bash
  ros2 launch haptic teach_prepare.py reset:=true left_sn:=<LEFT_SN> right_sn:=<RIGHT_SN>
  ```
- **Policy Bridge Testing**: see [docs/TEST_ACT_BRIDGE.md](docs/TEST_ACT_BRIDGE.md) and [docs/TEST_DP_BRIDGE.md](docs/TEST_DP_BRIDGE.md).
