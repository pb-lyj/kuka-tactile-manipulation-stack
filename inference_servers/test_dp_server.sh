#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
exec conda run --no-capture-output -n dp_py311 python dp_inference_server.py
