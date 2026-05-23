#!/usr/bin/env bash
set -e

echo "🚀 初始化智能旅行规划 Agent 环境..."
echo ""

# 创建虚拟环境
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# 激活虚拟环境并安装依赖
source venv/bin/activate
pip install -r engine/requirements.txt

# 创建必要目录
mkdir -p output engine/cache

echo ""
echo "✅ 环境初始化完成"
echo ""
echo "运行示例："
echo "  travel-planner --origin 北京 --destination 西安 --days 4 --budget-type per_person --budget 3500 --style 人文古迹"
