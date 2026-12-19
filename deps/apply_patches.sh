#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
STACK_DIR="${WS_ROOT}/src/lbr_fri_ros2_stack"
PATCH_FILE="${SCRIPT_DIR}/patches/lbr_fri_ros2_stack.patch"

if [ ! -e "${STACK_DIR}/.git" ]; then
  echo "Submodule src/lbr_fri_ros2_stack not initialized. Initializing submodules first..."
  git -C "${WS_ROOT}" submodule update --init --recursive
fi

if git -C "${STACK_DIR}" apply --reverse --check "${PATCH_FILE}" 2>/dev/null; then
  echo "Patch already applied to src/lbr_fri_ros2_stack."
else
  echo "Applying local admittance controller & 200Hz control loop patch..."
  git -C "${STACK_DIR}" apply --check "${PATCH_FILE}"
  git -C "${STACK_DIR}" apply "${PATCH_FILE}"
  echo "Patch applied successfully!"
fi
