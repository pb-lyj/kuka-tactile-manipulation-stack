# Tac3D-Core Binary & Sensor Calibration Setup

For licensing, privacy, and repository-size reasons, this public repository **does not** distribute:
- The proprietary `Tac3D` Linux binary (`Tac3D-Core/Tac3D`)
- Hardware-specific sensor serial numbers, license keys, or calibration matrices (`MatrixK.csv`, `HD_Matrix.csv`, marker tables)

## How to Install Locally

1. Obtain `Tac3D-SDK-v3.3.0` and your sensor calibration folders (e.g., `DL1-GWMxxxx`) from the Tac3D vendor.
2. Place the `Tac3D` executable directly under this folder (`src/Tac3D-SDK-v3.3.0/Tac3D-Core/Tac3D`) and make it executable (`chmod +x Tac3D`).
3. Place each sensor's calibration folder under `src/Tac3D-SDK-v3.3.0/Tac3D-Core/config/<SENSOR_SN>/`.
   See `config/SENSOR_SN_TEMPLATE/` for the expected directory layout:
   ```text
   config/<SENSOR_SN>/
   ├── checklist.yaml
   ├── datasheet.yaml
   ├── sensor.yaml
   ├── ContactDetector/HD_Matrix.csv
   ├── DMP4_by_Zhang/{markers.txt, neighbours.txt, offsets.txt, offsets_ptr.txt, order.txt, seeds.txt, sequence.txt}
   ├── Force_by_Zhang/MatrixK.csv
   └── Reconstruction3D2/{faces.txt, parameters.yaml}
   ```
4. Launch sensors via ROS 2:
   ```bash
   export TAC3D_CORE_DIR=$(pwd)/src/Tac3D-SDK-v3.3.0/Tac3D-Core
   ros2 launch haptic tac3d_broadcast.py left_sn:=<LEFT_SN> right_sn:=<RIGHT_SN> left_dev:=2 right_dev:=4
   ```
5. Runtime log directories (`*_Log/`) are ignored by `.gitignore` automatically.
