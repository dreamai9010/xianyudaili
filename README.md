# 🚀 Xianyu AutoAgent - 智能闲鱼客服机器人系统

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/) [![License](https://img.shields.io/badge/license-GPL--3.0-green)](./LICENSE)

专为闲鱼平台打造的 AI 值守解决方案，实现 7×24 小时自动化客服，支持多专家协同决策、智能议价、多商品差异化话术与自动发货。

> 本项目基于开源项目 [shaxiu/XianyuAutoAgent](https://github.com/shaxiu/XianyuAutoAgent)（GPL-3.0）二次开发，在其基础上新增了**多商品话术、自动发货 + 卡密库存、Telegram 通知、风控自动恢复**等能力。

## 🌟 核心特性

| 模块 | 特性 |
| ---- | ---- |
| 智能对话 | LLM 自动回复 + 上下文记忆 + 意图路由（议价/技术/客服多专家动态分发） |
| 议价系统 | 阶梯降价策略，按议价轮次动态调温 |
| 多商品话术 | 不同商品 ID 映射到不同话术组，未接入的商品返回人工提示 |
| 自动发货 | 买家付款后自动发货：普通商品发固定文案，卡密类商品自动发码并扣减库存 |
| Telegram 通知 | 新消息 / 新订单 / 付款 / 发货 / 库存耗尽 实时推送（可选） |
| 风控自恢复 | 触发风控或 Cookie 过期时自动暂停并通知，检测到 `.env` 更新后自动恢复，无需重启 |
| 仅响应自有商品 | 自动忽略你作为买家咨询他人商品的会话 |

## 🚴 快速开始

### 环境要求
- Python 3.8+

### 安装步骤

```bash
# 1. 克隆仓库
git clone https://github.com/dreamai9010/xianyudaili.git
cd xianyudaili

# 2. 创建虚拟环境并安装依赖
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. 配置环境变量
cp .env.example .env
#   编辑 .env，至少填写 API_KEY 和 COOKIES_STR

# 4. 运行
python main.py
```

> Cookie 获取：浏览器登录闲鱼网页端 → F12 打开控制台 → Console 标签执行 `copy(document.cookie)` → 粘贴到 `.env` 的 `COOKIES_STR`。

### 安全重启

提供 `restart.sh` 一键安全重启（自动停旧进程、`setsid` 脱离会话启动、检查存活并打印日志）：

```bash
bash restart.sh
```

## ⚙️ 配置说明

所有配置见 `.env.example`，关键项：

| 变量 | 说明 |
| ---- | ---- |
| `API_KEY` | 大模型 API Key（默认通义千问，阿里云百炼平台获取） |
| `COOKIES_STR` | 闲鱼网页端 Cookie |
| `MODEL_NAME` | 模型名称，默认 `qwen-turbo` |
| `TOGGLE_KEYWORDS` | 人工/自动 接管切换关键词，默认句号 `。` |
| `AUTO_DELIVERY` | 是否自动发货 |
| `DELIVERY_TEXT` | 普通商品发货文案（`\n` 表示换行） |
| `TG_BOT_TOKEN` / `TG_CHAT_ID` | Telegram 通知配置（留空则不通知） |

## 🗂️ 自定义话术

### 基础提示词
`prompts/` 下的四个专家提示词，去掉模板文件名里的 `_example` 即可生效（否则读取默认模板）：

- `classify_prompt.txt` 意图分类
- `price_prompt.txt` 议价专家
- `tech_prompt.txt` 技术专家
- `default_prompt.txt` 默认客服

### 多商品差异化话术
1. 复制 `prompts/product_map.json.example` 为 `prompts/product_map.json`，填写「商品ID → 话术组」映射
2. 为每个话术组创建：
   - `prompts/knowledge/<组名>.txt` 产品知识库（参考 `group_a.txt.example`）
   - `prompts/system_prompt/<组名>.txt` 角色提示词（参考 `group_a.txt.example`）
3. 未在映射表中的商品会返回「此商品未接入自动回复，待人工上线回复您」

### 卡密/激活码自动发货
复制 `data/codes.json.example` 为 `data/codes.json`，按「商品ID → 可用码数组」配置库存。买家付款后自动发出一个码并从库存移除，库存耗尽会通过 Telegram 预警。

## 🤝 致谢

- 上游项目：[shaxiu/XianyuAutoAgent](https://github.com/shaxiu/XianyuAutoAgent)
- 底层 API 参考：[cv-cat/XianYuApis](https://github.com/cv-cat/XianYuApis)

## 📄 许可证

本项目遵循 [GPL-3.0](./LICENSE) 协议开源，二次分发须同样开源并保留许可证与署名。

## 🛡 免责声明

⚠️ 本项目仅供学习与技术交流，使用者需遵守闲鱼平台规则及相关法律法规，因使用本项目产生的任何后果由使用者自行承担。
