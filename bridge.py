#!/usr/bin/env python3
"""
飞书机器人 → AI 直连桥接
无需 OpenClaw，通过 lark-cli WebSocket 长连接接收消息，调用 AI API 执行 skill 逻辑。

支持多个 AI 提供商（通过环境变量切换）：
  DeepSeek（推荐，最便宜）：
    export AI_PROVIDER=deepseek
    export AI_API_KEY=sk-...
    python3 bridge.py

  豆包（字节自己的）：
    export AI_PROVIDER=doubao
    export AI_API_KEY=...
    export AI_MODEL=doubao-pro-32k   # 可选，覆盖默认模型
    python3 bridge.py

  通义千问（有免费额度）：
    export AI_PROVIDER=qwen
    export AI_API_KEY=sk-...
    python3 bridge.py

  Claude（原版）：
    export AI_PROVIDER=claude
    export AI_API_KEY=sk-ant-...
    python3 bridge.py
"""

import sys
import os
import re
import json
import subprocess
import tempfile
from openai import OpenAI

# ── AI 提供商配置 ──────────────────────────────────────────
PROVIDERS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "key_env": "AI_API_KEY",
    },
    "doubao": {
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "model": "doubao-seed-2-0-pro-260215",
        "key_env": "AI_API_KEY",
    },
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "key_env": "AI_API_KEY",
    },
    "claude": {
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-sonnet-4-6",
        "key_env": "AI_API_KEY",
    },
}

# ── 触发词正则 ─────────────────────────────────────────────
# 匹配：cc，请帮我看看 XXX 的数据 / cc，帮我查一下 XXX 的数据
TRIGGER = re.compile(
    r'cc[，,]\s*(?:请)?帮我?(?:看看|查一下|查查)\s*(.+?)\s*的数据',
    re.IGNORECASE
)

# ── AI 客户端（兼容 OpenAI 格式） ─────────────────────────
def get_ai_client():
    provider_name = os.environ.get("AI_PROVIDER", "deepseek").lower()
    provider = PROVIDERS.get(provider_name)
    if not provider:
        print(f"❌ 不支持的 AI_PROVIDER: {provider_name}，可选：{list(PROVIDERS.keys())}", file=sys.stderr)
        sys.exit(1)

    api_key = os.environ.get("AI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print(f"❌ 未设置 AI_API_KEY，请运行：export AI_API_KEY=你的key", file=sys.stderr)
        sys.exit(1)

    model = os.environ.get("AI_MODEL") or provider["model"]
    client = OpenAI(api_key=api_key, base_url=provider["base_url"])
    print(f"🧠 使用 AI：{provider_name} / {model}", file=sys.stderr)
    return client, model

# ── Step 1：搜索文档 ───────────────────────────────────────
def search_docs(feature_name):
    r = subprocess.run(
        ["lark-cli", "docs", "+search", "--query", feature_name, "--as", "user"],
        capture_output=True, text=True
    )
    try:
        data = json.loads(r.stdout)
    except Exception:
        return []

    DATA_KEYWORDS = ["数据", "看板", "分析", "报告", "下钻", "转化", "漏斗", "UV", "PV", "点击率"]
    urls = []
    for item in data.get("data", {}).get("results", []):
        if item["result_meta"].get("doc_types") != "DOCX":
            continue
        text = item.get("title_highlighted", "") + item.get("summary_highlighted", "")
        if any(kw in text for kw in DATA_KEYWORDS):
            urls.append(item["result_meta"]["url"])
        if len(urls) >= 3:
            break
    return urls

# ── Step 2：读取文档内容 ───────────────────────────────────
def fetch_doc(url):
    r = subprocess.run(
        ["lark-cli", "docs", "+fetch", "--doc", url, "--as", "user"],
        capture_output=True, text=True
    )
    try:
        data = json.loads(r.stdout)
        if data.get("ok"):
            title = data["data"]["title"]
            content = data["data"]["markdown"][:4000]  # 截取前4000字
            return f"## {title}\n{content}"
    except Exception:
        pass
    return ""

# ── Step 3：AI 提炼简报（兼容所有提供商） ─────────────────
def summarize(client, model, feature_name, raw_content):
    resp = client.chat.completions.create(
        model=model,
        max_tokens=800,
        messages=[{
            "role": "user",
            "content": f"""以下是关于「{feature_name}」功能的飞书文档内容。
请提炼成约200字的数据简报，严格按照以下格式输出（有数据则写，无则略去该行）：

数据周期：XXX
整体流量：XXX
主流程漏斗：
- 步骤1：XX%
- 步骤2：XX%
关键卡点：
- 卡点1：XXX
- 卡点2：XXX
核心结论：一句话总结当前最大问题

--- 文档内容 ---
{raw_content}
"""
        }]
    )
    return resp.choices[0].message.content.strip()

# ── Step 4：发送飞书卡片 ───────────────────────────────────
def send_card(user_id, feature_name, summary):
    # 将 summary 文本拆成卡片 elements
    elements = []
    current_section = None
    current_lines = []

    SECTION_MAP = {
        "数据周期": ("**🗓 数据周期**", None),
        "整体流量": ("**📊 整体流量**", None),
        "主流程漏斗": ("**🔽 主流程漏斗**", None),
        "关键卡点": ("**⚠️ 关键卡点**", None),
        "核心结论": ("**💡 核心结论**", None),
    }

    def flush(title, lines):
        if not lines:
            return
        content = "\n".join(lines).strip()
        if content:
            elements.append({"tag": "hr"})
            elements.append({"tag": "markdown", "content": f"{title}\n{content}"})

    for line in summary.split("\n"):
        matched = False
        for key, (label, _) in SECTION_MAP.items():
            if line.startswith(key + "：") or line.startswith(key + ":"):
                if current_section:
                    flush(SECTION_MAP[current_section][0], current_lines)
                current_section = key
                current_lines = [line.split("：", 1)[-1].split(":", 1)[-1].strip()]
                matched = True
                break
        if not matched and current_section:
            current_lines.append(line)

    if current_section:
        flush(SECTION_MAP[current_section][0], current_lines)

    if not elements:
        # fallback：直接展示完整 summary
        elements = [{"tag": "markdown", "content": summary}]
    else:
        elements = elements[1:]  # 去掉第一个多余的 hr

    card = {
        "schema": "2.0",
        "header": {
            "title": {"tag": "plain_text", "content": f"{feature_name} 功能数据简报"},
            "template": "blue"
        },
        "body": {"elements": elements}
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(card, f, ensure_ascii=False, indent=2)
        tmp = f.name

    subprocess.run([
        "lark-cli", "im", "+messages-send",
        "--user-id", user_id,
        "--as", "bot",
        "--msg-type", "interactive",
        "--content", open(tmp, encoding="utf-8").read()
    ])
    os.unlink(tmp)

# ── 发送纯文本消息 ─────────────────────────────────────────
def send_text(user_id, text):
    subprocess.run([
        "lark-cli", "im", "+messages-send",
        "--user-id", user_id,
        "--as", "bot",
        "--text", text
    ])

# ── 主循环：监听飞书消息事件 ───────────────────────────────
def main():
    client, model = get_ai_client()
    print("🤖 飞书机器人已启动，等待消息中...", file=sys.stderr)
    print("   触发方式：cc，请帮我看看 <功能名称> 的数据", file=sys.stderr)

    proc = subprocess.Popen(
        ["lark-cli", "event", "+subscribe",
         "--event-types", "im.message.receive_v1",
         "--as", "bot", "--quiet"],
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1
    )

    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        try:
            msg = event.get("event", {}).get("message", {})
            raw_content = msg.get("content", "{}")
            text = json.loads(raw_content).get("text", "")
            # 去除 @机器人 标记
            text = re.sub(r'@\S+', '', text).strip()

            sender_id = (
                event.get("event", {})
                    .get("sender", {})
                    .get("sender_id", {})
                    .get("open_id", "")
            )

            if not sender_id:
                continue

            m = TRIGGER.search(text)
            if not m:
                continue

            feature_name = m.group(1).strip()
            print(f"📥 收到请求：{feature_name}  来自：{sender_id}", file=sys.stderr)

            # 立即回复"处理中"
            send_text(sender_id, f'正在搜索「{feature_name}」相关数据文档，请稍候...')

            # 搜索文档
            urls = search_docs(feature_name)
            if not urls:
                send_text(sender_id, f'未找到「{feature_name}」的相关数据文档，请确认功能名称或提供文档链接。')
                continue

            print(f"   找到 {len(urls)} 篇文档，开始读取...", file=sys.stderr)

            # 读取文档
            contents = [fetch_doc(url) for url in urls]
            raw = "\n\n".join(c for c in contents if c)

            if not raw.strip():
                send_text(sender_id, f'文档内容读取失败，请检查权限或稍后重试。')
                continue

            # Claude 提炼简报
            print("   调用 Claude 提炼简报...", file=sys.stderr)
            summary = summarize(client, model, feature_name, raw)

            # 发送卡片
            send_card(sender_id, feature_name, summary)
            print(f"✅ 卡片已发送给 {sender_id}", file=sys.stderr)

        except Exception as e:
            print(f"⚠️  处理消息出错：{e}", file=sys.stderr)

if __name__ == "__main__":
    main()
