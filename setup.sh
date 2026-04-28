#!/bin/bash
set -e

echo "======================================"
echo "  飞书数据分析机器人 - 一键安装配置"
echo "======================================"
echo ""

# Step 1: 检查依赖
echo "【1/5】检查依赖..."
command -v node >/dev/null 2>&1 || { echo "❌ 请先安装 Node.js: https://nodejs.org"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "❌ 请先安装 Python 3"; exit 1; }

if ! command -v lark-cli >/dev/null 2>&1; then
    echo "   正在安装 lark-cli..."
    npm install -g @larksuite/cli
fi

python3 -c "import openai" 2>/dev/null || {
    echo "   正在安装 Python openai 包..."
    pip3 install openai
}
echo "✅ 依赖就绪"
echo ""

# Step 2: 配置飞书应用（如未配置）
echo "【2/5】配置飞书应用..."
if lark-cli doctor 2>&1 | grep -q "not configured\|未配置\|no app"; then
    echo "   未检测到飞书配置，即将发起授权..."
    echo "   请在浏览器中打开弹出的链接，完成飞书应用授权"
    lark-cli config init --new
else
    echo "✅ 飞书应用已配置，跳过"
fi
echo ""

# Step 3: 授权飞书文档权限（user 身份）
echo "【3/5】授权飞书文档读取权限..."
echo "   即将打开授权链接，请在浏览器中用【你自己的飞书账号】完成授权"
lark-cli auth login --scope "docs:document:readonly"
echo "✅ 文档权限授权完成"
echo ""

# Step 4: 填写 AI API Key
echo "【4/5】配置 AI API Key..."
echo ""
echo "   支持以下 AI 提供商（选一个即可）："
echo "   1) 豆包（Doubao/Volcengine Ark）- 推荐"
echo "      申请地址: https://console.volcengine.com/ark"
echo "   2) DeepSeek"
echo "      申请地址: https://platform.deepseek.com"
echo "   3) 通义千问（Qwen）"
echo "      申请地址: https://dashscope.aliyun.com"
echo ""

read -p "   请选择提供商 [1/2/3，默认1]: " provider_choice
case "$provider_choice" in
    2) AI_PROVIDER="deepseek" ;;
    3) AI_PROVIDER="qwen" ;;
    *) AI_PROVIDER="doubao" ;;
esac

read -p "   请输入你的 API Key: " user_api_key
if [ -z "$user_api_key" ]; then
    echo "❌ API Key 不能为空，退出"
    exit 1
fi

# 写入 .env 文件
cat > "$(dirname "$0")/.env" <<EOF
AI_PROVIDER=${AI_PROVIDER}
AI_API_KEY=${user_api_key}
EOF

echo "✅ API Key 已保存到 .env 文件"
echo ""

# Step 5: 验证
echo "【5/5】验证配置..."
python3 - <<PYEOF
import os, sys
from openai import OpenAI

provider_map = {
    "deepseek": ("https://api.deepseek.com", "deepseek-chat"),
    "doubao": ("https://ark.cn-beijing.volces.com/api/v3", "doubao-seed-2-0-pro-260215"),
    "qwen": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
}
provider = "${AI_PROVIDER}"
api_key = "${user_api_key}"
base_url, model = provider_map[provider]

try:
    client = OpenAI(api_key=api_key, base_url=base_url)
    r = client.chat.completions.create(model=model, max_tokens=10, messages=[{"role":"user","content":"hi"}])
    print(f"✅ AI 连接成功（{provider} / {model}）")
except Exception as e:
    print(f"❌ AI 连接失败: {e}")
    print("   请检查 API Key 是否正确，或模型是否已在控制台激活")
    sys.exit(1)
PYEOF

echo ""
echo "======================================"
echo "✅ 配置完成！启动机器人请运行："
echo ""
echo "   ./start.sh"
echo ""
echo "或手动运行："
echo "   source .env && python3 bridge.py"
echo "======================================"
