#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[1/2] Initializing pinned KUKA ROS 2 submodules (fri, lbr_fri_idl, lbr_fri_ros2_stack)..."
git -C "${WS_ROOT}" submodule sync --recursive
git -C "${WS_ROOT}" submodule update --init --recursive

echo "[2/2] Applying local admittance controller & 200Hz control loop patch..."
bash "${SCRIPT_DIR}/apply_patches.sh"

echo "Done! Next run: colcon build --symlink-install"
