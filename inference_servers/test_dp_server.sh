#!/bin/bash
"""
DP服务器测试脚本
测试DP推理服务器的启动、模型加载和推理功能
"""

echo "================================================================"
echo "DP推理服务器测试"
echo "================================================================"
echo ""

# 检查conda环境
if ! command -v conda &> /dev/null; then
    echo "❌ 错误: conda未安装"
    exit 1
fi

# 检查dp_py311环境
if ! conda env list | grep -q "dp_py311"; then
    echo "❌ 错误: dp_py311环境不存在"
    echo "   请先创建环境: cd TAC_ACT/dp_tactile && conda env create -f environment_simple.yml"
    exit 1
fi

# 检查checkpoint
CHECKPOINT="<PATH_TO_WORKSPACE>/inference_servers/dp_tactile/data/outputs/best_model.ckpt"
if [ ! -f "$CHECKPOINT" ]; then
    echo "❌ 错误: Checkpoint不存在: $CHECKPOINT"
    exit 1
fi

echo "✓ 环境检查通过"
echo ""
echo "启动DP推理服务器..."
echo "================================================================"
echo ""

cd <PATH_TO_WORKSPACE>/inference_servers
conda run -n dp_py311 python dp_inference_server.py
