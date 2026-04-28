# 飞书数据分析机器人

在飞书里对机器人说一句话，自动搜索文档、提炼数据简报，以卡片形式发回给你。

**触发方式：**
```
cc，请帮我看看 AI入驻 的数据
cc，帮我查一下 门店装修 的数据
```

---

## 快速开始

### 前置条件

在开始之前，你需要准备：

1. **飞书机器人配置信息**
   - App ID：`cli_a944c746c1789bde`
   - App Secret：私信联系项目负责人获取（相当于机器人的密码，不公开）

2. **AI API Key**（自己申请，选一个即可）
   | 提供商 | 申请地址 | 推荐指数 |
   |--------|---------|---------|
   | 豆包（Doubao） | https://console.volcengine.com/ark | ⭐⭐⭐ 推荐 |
   | DeepSeek | https://platform.deepseek.com | ⭐⭐⭐ 推荐 |
   | 通义千问 | https://dashscope.aliyun.com | ⭐⭐ 有免费额度 |

### 安装步骤

```bash
# 1. 下载代码
git clone https://github.com/shaylacui608-coder/data-check-feishu-skills.git
cd data-check-feishu-skills

# 2. 一键配置（按提示操作即可）
./setup.sh

# 3. 启动机器人
./start.sh
```

`setup.sh` 会引导你完成：
- ✅ 安装 lark-cli 和 Python 依赖
- ✅ 绑定飞书机器人（需要输入 App ID 和 App Secret）
- ✅ 用你自己的飞书账号授权文档读取权限
- ✅ 填写你自己的 AI API Key（保存在本地，不会上传）
- ✅ 自动验证配置是否正确

---

## 工作原理

```
你在飞书发消息
      │
      ▼
bridge.py 监听消息（WebSocket 长连接）
      │
      ▼
提取功能关键词（如"AI入驻"）
      │
      ▼
lark-cli docs +search  →  搜索你的飞书文档
      │
      ▼
lark-cli docs +fetch   →  读取最相关的 1~3 篇
      │
      ▼
AI 提炼 200 字数据简报
      │
      ▼
lark-cli im +messages-send  →  卡片发回你的飞书
```

---

## 隐私与安全

| 内容 | 说明 |
|------|------|
| 飞书文档 | 只能搜索和读取**你自己账号**有权限的文档 |
| AI API Key | 保存在本地 `.env` 文件，已加入 `.gitignore`，不会上传 |
| 飞书 Token | lark-cli 存储在本地，每人独立授权 |

---

## 常见问题

**Q：运行 `./setup.sh` 提示"没有权限"**
```bash
chmod +x setup.sh start.sh
```

**Q：搜索不到文档**
确认你的飞书账号对相关文档有访问权限，且文档类型为「飞书文档（DOCX）」。

**Q：AI 连接失败**
检查 API Key 是否正确，以及对应模型是否已在控制台激活。

**Q：机器人没有回应**
确认飞书机器人已开启「接收消息」权限，并且你已将机器人添加到会话中。
