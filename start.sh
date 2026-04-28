#!/bin/bash
ENV_FILE="$(dirname "$0")/.env"

if [ ! -f "$ENV_FILE" ]; then
    echo "❌ 未找到 .env 文件，请先运行 ./setup.sh 完成配置"
    exit 1
fi

export $(grep -v '^#' "$ENV_FILE" | xargs)

echo "🤖 启动飞书数据分析机器人..."
echo "   AI 提供商: $AI_PROVIDER"
echo "   触发方式: cc，请帮我看看 <功能名称> 的数据"
echo "   按 Ctrl+C 停止"
echo ""

python3 "$(dirname "$0")/bridge.py"
