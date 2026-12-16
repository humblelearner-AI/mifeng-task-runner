# mifeng-task-runner

用 iPhone 的 WebDriverAgent（WDA）完成网易小蜜蜂内活动任务的界面自动化工具。v0.1.0 以“青春护粮安 共赴好食光”为示例 preset。

> **风险告知（摘要）**：这是非官方项目，与网易/小蜜蜂无关联。自动化操作可能触发账号风控、导致积分撤销或账号受限；加入群聊、发笔记、发聊天消息都会留下公开记录。使用前请阅读 [RISK.md](RISK.md) 与 [docs/environment.md](docs/environment.md)。

## 功能

- `doctor`：检查 Python、`pymobiledevice3`、USB 设备、WDA 和 App
- `init`：自动识别 iPhone UDID 并生成 `config.toml`
- `status`：从当前活动页读取积分和任务完成状态
- `list`：列出 preset 里的任务、积分与每日/一次性分类
- `run`：执行单个任务（如加入社团、看视频、聊天、发笔记）
- `daily`：按配置顺序执行每日任务
- `plan`：按当前积分估算达到目标所需天数
- `--dry-run`：只打印步骤，不操作手机
- `--yes`：确认会公开发布内容、发聊天消息或加入群聊的操作

学生认证需要学校信息、学生卡/学生证照片或学信网认证，本项目将它保留为手动步骤。

## 环境要求

| 项目 | 要求 |
|---|---|
| 手机 | 已安装并登录网易小蜜蜂的 iPhone |
| App | 网易小蜜蜂 iOS 2.84.0（示例 preset 基于此版本） |
| 系统 | App 最低 iOS 18.0；本项目在 iOS 27.2.1 上实测 |
| WDA | 已安装并运行 WebDriverAgent（推荐 Appium WebDriverAgent） |
| 电脑 | Python 3.11+；Windows 已实测，macOS/Linux 代码路径相同 |
| 连接 | USB 连接手机，解锁并信任电脑；建议关闭自动锁屏 |
| 网络 | 普通使用不需要抓包或安装 CA |

更完整的适配矩阵见 [docs/environment.md](docs/environment.md)。

## 安装

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

macOS / Linux：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

也可以直接 `pip install .`。发布包解压后在同一目录运行这些命令。

## 快速开始

1. 在电脑上启动 WebDriverAgent，确认 WDA 端口为 `8100`。
2. 打开手机上的网易小蜜蜂，从小蜜蜂 AI 对话发送“青春护粮安”，点击回复里的活动链接，停在**青春护粮**活动页。
3. 初始化并检查环境：

```powershell
mifeng-runner init
mifeng-runner doctor --json
mifeng-runner status --json
```

4. 查看任务和预演：

```powershell
mifeng-runner list --json
mifeng-runner run publish_note --dry-run
```

5. 确认公开内容后执行：

```powershell
mifeng-runner run publish_note --yes
mifeng-runner run chat --yes
```

`daily` 会先执行 `publish_note`，最后执行 `chat`。聊天结束后手机会停在聊天页；第二天重新打开活动页后再运行。也可以把两个任务分成两次 `run` 分别执行。

## 配置

`init` 生成的 `config.toml` 包含：

```toml
[device]
udid = "auto"
wda_port = 8100
bundle_id = "com.netease.community"
wda_timeout = 20.0

[activity]
preset = "qingchun-huliang"
activity_id = "TaskActivity-94dd095d9981"

[content]
note_text = "节粮爱粮，从我做起。今天也把饭吃干净了，减少浪费，珍惜每一粒粮食。#光盘节粮行动"
chat_text = "早餐吃了2个鸡蛋、一杯牛奶和一个馒头，请帮我记录到今日饮食，估算一下热量。"

[run]
settle_seconds = 2.0
return_attempts = 6
daily_tasks = ["publish_note", "chat"]
one_time_tasks = ["join_club", "watch_video"]
manual_tasks = ["student_auth"]
```

- `udid = "auto"` 会选择第一个 USB 连接的 iPhone；多台设备时填写具体 UDID。
- `note_text` 和 `chat_text` 会发送到公开俱乐部或 AI 聊天记录，请按自己的意思修改。
- `config.toml`、日志和抓包都属于本机数据，已在 `.gitignore` 中排除。
- 手机使用中文界面时示例 preset 可直接对应；其他语言需要新建或修改 preset。

## 示例 preset 的实测状态

2026-12-16 在 iPhone15,4 / iOS 27.2.1 / 网易小蜜蜂 2.84.0（995）上，通过 WDA 实际完成了：

- 加入“光盘节粮行动”社团并进入社团群聊（+2）
- 观看学习视频《节粮微课堂，看一碗饭的学问多少》（+5）
- 和 AI 聊天并让它记录一餐（+3）
- 在社团发布一篇节粮笔记（+3）

活动当前显示 13/40 分；学生认证 +3 留给用户手动完成。完成认证后当天 16 分，之后每天通过“发笔记 +3”和“聊天 +3”积累 6 分，含今天 5 天可到 40 分。没有做学生认证时，需要含今天 6 个自然日（每天 6 分）。计算基于任务页面的“每人 1 次 / 每日 1 次”说明，具体以 App 当日规则为准。

详细记录见 [docs/qingchun-huliang.md](docs/qingchun-huliang.md)。

## 自动化边界

- 活动复用小蜜蜂主账号登录态，**没有独立的小程序登录页**。本项目的起点是“小蜜蜂已登录且活动页在前台”。
- 主账号登录、验证码、切换小蜜蜂主账号不在本项目范围内；没有内置任何账号、token 或 session header。
- 学生认证保留为手动步骤。
- 公开笔记使用模板文字 `节粮爱粮，从我做起……`。正式运行前请确认内容和可见范围。
- 加入社团的流程会进入群聊；跳过、退出或重新加入的行为取决于 App 当前版本。
- 任务按钮缺失时 `run` 会跳过并提示“可能已完成或文案变化”，不会猜测其他按钮。
- 视频等待固定为 60 秒，网络慢或视频版本变更时在 preset 中调整 `seconds`。

## AI agent 用法

项目提供 [SKILL.md](SKILL.md)，其他具备本地命令执行能力的 AI agent（如 Claude Code、Codex、支持 MCP 的客户端）可以按其中的流程调用：

- 使用 `--json` 的命令输出，便于机器读取
- 先 `doctor --json`
- 再 `status --json` 确认活动页与积分
- `run --dry-run` 查看步骤
- 公开操作需要用户确认后再加 `--yes`

v0.1.0 以 CLI 和 `SKILL.md` 为集成接口；MCP server 留作后续扩展。云端纯聊天客户端需要本地 agent、MCP 桥接或由用户在本机运行命令。

## 测试

不连接手机也能运行离线测试：

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

CI 在 Ubuntu / Windows / macOS 和多个 Python 版本上运行同一组测试，见 [.github/workflows/ci.yml](.github/workflows/ci.yml)。设备相关的 `doctor`、`status` 和 `run` 需要真实 iPhone 与 WDA，CI 不覆盖。

## 开发

- Python 代码在 `src/mifeng_runner/`
- preset 在 `src/mifeng_runner/presets/`
- 抓包得到的接口线索在 [docs/qingchun-huliang.md](docs/qingchun-huliang.md)
- 项目结构、隐私边界见 [docs/ai-agents.md](docs/ai-agents.md)

## 许可

MIT，见 [LICENSE](LICENSE)。
