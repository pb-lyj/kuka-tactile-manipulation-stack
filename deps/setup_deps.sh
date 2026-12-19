#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[1/2] Importing upstream KUKA ROS 2 dependencies into ${WS_ROOT}/src ..."
vcs import "${WS_ROOT}/src" < "${SCRIPT_DIR}/kuka_deps.repos"

echo "[2/2] Applying local admittance controller & 200Hz control loop patch ..."
git -C "${WS_ROOT}/src/lbr_fri_ros2_stack" apply --check "${SCRIPT_DIR}/patches/lbr_fri_ros2_stack.patch" && \
  git -C "${WS_ROOT}/src/lbr_fri_ros2_stack" apply "${SCRIPT_DIR}/patches/lbr_fri_ros2_stack.patch"

echo "Done! Next run: colcon build --symlink-install"
