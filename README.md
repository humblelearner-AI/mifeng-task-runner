# mifeng-task-runner

网易小蜜蜂活动任务的界面自动化工具，支持两条路线：

- **iPhone / WebDriverAgent（WDA）**：从 v0.1.0 延续，示例为“青春护粮安 共赴好食光”
- **Windows / 应用宝电脑版（Tencent Androws，Android 13）**：v0.2.0 新增，不需要 iPhone 或真机

[![CI](https://github.com/humblelearner-AI/mifeng-task-runner/actions/workflows/ci.yml/badge.svg)](https://github.com/humblelearner-AI/mifeng-task-runner/actions/workflows/ci.yml)

> **风险告知（摘要）**：这是非官方项目，与网易/小蜜蜂无关联。自动化操作可能触发账号风控、导致积分撤销或账号受限；加入群聊、发笔记、发聊天消息都会留下公开记录，笔记还会进入所选社团蜂巢的公开信息流。使用前请阅读 [RISK.md](RISK.md) 与 [docs/environment.md](docs/environment.md)。

## 功能

- `doctor`：检查当前平台的运行环境
- `init`：自动检测 iPhone 或 Android/应用宝设备并生成 `config.toml`
- `status`：从当前活动页读取积分和任务完成状态
- `list`：列出 preset 里的任务、积分与每日/一次性分类
- `run`：执行单个任务，如聊天、发笔记、加入社团、看视频
- `daily`：按配置顺序执行每日任务
- `plan`：按当前积分估算达到目标所需天数
- `--dry-run`：只打印步骤，不操作设备
- `--yes`：确认会公开发布内容、发送聊天消息或加入群聊的操作

学生认证需要学校信息、学生卡/学生证照片或学信网认证，项目在两条路线里都将它保留为手动步骤。

## 环境要求

### iPhone 路线

| 项目 | 要求 |
|---|---|
| 手机 | 已安装并登录网易小蜜蜂的 iPhone |
| App | 网易小蜜蜂 iOS 2.84.0（示例 preset 基于此版本） |
| 系统 | App 最低 iOS 18.0；0.1.0 在 iOS 27.2.1 上实测 |
| WDA | 已安装并运行 WebDriverAgent（推荐 Appium WebDriverAgent） |
| 电脑 | Python 3.11+；Windows 已实测，macOS/Linux 代码路径相同 |
| 连接 | USB 连接手机，解锁并信任电脑；建议关闭自动锁屏 |

### Windows / 应用宝路线

| 项目 | 要求 |
|---|---|
| 电脑 | Windows 10/11，Python 3.11+ |
| Android 运行时 | 应用宝电脑版（Tencent Androws），Android 13 |
| App | 网易小蜜蜂 Android **2.87.0 或更新**；2.31.0 没有活动入口 |
| 应用窗口 | 已在应用宝中启动网易小蜜蜂，窗口处于前台（虚拟显示 758×1348 已实测） |
| ADB | `adb` 在 PATH 中，或从 scrcpy 安装目录/Android SDK 找到；可用 `adb_path` 指定 |
| Pillow | 随项目依赖安装；用于定位被无障碍半屏截断的底部任务按钮和聊天活动链接 |
| 文本输入 | 使用 Android 系统剪贴板桥，不需要额外手机、root 或键盘 App |
| 网络 | 普通使用不需要抓包或安装 CA 证书 |

当前 Android preset 自动完成每日任务 **发笔记 (+3)**、**聊天 (+3)**，以及一次性任务 **加入社团 (+2)**、**看视频 (+5)**。学生认证保留手动。你的账号里已完成的项会显示为已完成并跳过。

## 安装

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

macOS / Linux 的 WDA 路线：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

## iPhone / WDA 快速开始

1. 在电脑上启动 WebDriverAgent，确认 WDA 端口为 `8100`。
2. 在手机上打开网易小蜜蜂，从 AI 对话发送“青春护粮安”，点击回复里的活动链接，停在活动页。
3. 初始化并检查环境：

```powershell
mifeng-runner init --platform ios
mifeng-runner doctor --json
mifeng-runner status --json
```

4. 预演并执行：

```powershell
mifeng-runner run publish_note --dry-run
mifeng-runner run publish_note --yes
mifeng-runner run chat --yes
```

## Windows / 应用宝快速开始

1. 在应用宝电脑版中安装/更新网易小蜜蜂到 **2.87.0 或更新**，登录自己的小蜜蜂主账号。
2. 打开首页，点击底部 AI 对话框；发送“青春护粮安”，点击回复里的“欢迎参加……点击查看>”活动链接，停在活动页。
3. 初始化 Android 配置并检查：

```powershell
mifeng-runner init --platform android
mifeng-runner doctor --json
mifeng-runner status --json
```

4. 先预演，再确认执行：

```powershell
mifeng-runner daily --dry-run
mifeng-runner daily --yes
```

`daily` 的顺序是：

1. `publish_note`：从首页 `+` → `写文字` → `写想法` 生成文字卡片 → 发布页选择“社团”蜂巢 → 发布公开笔记。发布后会通过首页 AI 入口和聊天记录中的活动卡片回到活动页。
2. `chat`：活动页“去聊天” → 输入一餐描述 → 打开表情面板露出发送按钮 → 发送 → 等待 AI 记录 → 返回活动页。

一次性任务单独执行：

```powershell
mifeng-runner run join_club --yes
mifeng-runner run watch_video --yes
```

首次使用需确认 `config.toml` 中的 `content.note_text` 和 `content.chat_text`，公开内容会进入账号的公开记录。发布时选择的是 **“社团”蜂巢**；实测该入口能完成“在社团发布一篇节粮爱粮笔记”的 +3 分任务。

### Android 文本输入与显示

- Androws 的设备有多个虚拟显示，App 的活动页不总在 0 号显示。项目从 `dumpsys window` 自动寻找 `com.netease.community` 所在的可见窗口，再对该显示执行 `uiautomator dump` 和 `input -d <id>`。
- 2.87.0 的 Android 窗口只向无障碍接口暴露上半屏坐标。项目对底部固定控件使用 758×1348 归一化坐标；任务按钮通过对截图中的深色胶囊按钮排序识别，聊天里的活动链接通过蓝色文字位置识别，避免依赖被截断的控件坐标。
- 中文通过 `app_process` 调系统 `IClipboard`，再发 `KEYCODE_PASTE`。运行需要 Android 的 `adb shell` 权限；不需要 root。
- 应用宝的 `AndrowsLauncher.exe` 可用于把已打开的小蜜蜂窗口切回前台。路径不在常规位置时在 `device.androws_launcher` 指定。

## 配置

Windows / 应用宝的 `config.toml` 由 `mifeng-runner init --platform android` 生成，关键项：

```toml
platform = "android"

[device]
serial = "127.0.0.1:5555"   # "auto" 会优先选择 127.0.0.1:5555
package = "com.netease.community"
display_id = "auto"
adb_timeout = 60.0
auto_focus = true
androws_launcher = "auto"

[activity]
preset = "qingchun-huliang-android"
activity_id = "TaskActivity-94dd095d9981"

[content]
note_text = "节粮爱粮，从我做起。今天也把饭吃干净了，减少浪费，珍惜每一粒粮食。#光盘节粮行动"
chat_text = "早餐吃了2个鸡蛋、一杯牛奶和一个馒头，请帮我记录到今日饮食，估算一下热量。"

[run]
daily_tasks = ["publish_note", "chat"]
one_time_tasks = ["join_club", "watch_video"]
manual_tasks = ["student_auth"]
```

- `serial`、`udid`、`config.toml`、聊天内容和截图都属于本机数据；`config.toml` 已在 `.gitignore` 中排除。
- 如果 `display_id` 自动寻找失败，可以填活动页所在的虚拟显示编号（例如 `8`）作为兜底。
- 中文界面是当前示例 preset 的适配目标；其他语言界面需要新建 preset。

## 实测状态

### Android / 应用宝（2026-12-17）

环境：Windows + 应用宝电脑版（Tencent Androws），Android 13 / SDK 33，网易小蜜蜂 **2.87.0**，中文界面，虚拟显示 758×1348。

- 版本从 2.31.0 覆盖到 2.87.0 后，首页出现底部 AI 对话；旧版 2.31.0 发送关键词只得到普通聊天回复。
- Android 的“青春护粮安”活动页与 iOS 一样复用小蜜蜂主账号，**没有独立登录界面**。
- 已有账号实测完成：
  - AI 聊天并记录早餐：+3（16 → 19）
  - 通过首页 `+` → `写文字` → `写想法` 生成的文字卡片，发到“社团”蜂巢，并带 `#光盘节粮行动`：+3（19 → 22）
- 新账号 A（0 分）实测完成：
  - 加入“光盘节粮行动”社团和社团群：+2
  - 打开“小光”的《节粮微课堂，看一碗饭的学问多少》并播放：+5
  - AI 聊天并记录早餐：+3
  - 通过首页 `+` 发布文字笔记到“社团”蜂巢：+3
  - 最终 13/40；学生认证仍为手动
  - 其中 `publish_note`、`chat` 通过 `mifeng-runner` 端到端执行；`join_club`、`watch_video` 当轮用同一套 ADB 步骤手动验证
- 新账号 B（0 分）通过 `mifeng-runner` 端到端执行 `join_club`（+2）和 `watch_video`（+5），积分 0 → 7，两项 `status` 均为 `done`；四个可自动任务至此都有 CLI 端到端验证记录。

### iPhone / WDA（2026-12-16）

环境：iPhone15,4 / iOS 27.2.1 / 网易小蜜蜂 2.84.0（995）。已实测加入社团、看视频、AI 聊天记录饮食、在社团发笔记，共 13 分；学生认证 +3 留给用户手动完成。详细记录见 [docs/qingchun-huliang.md](docs/qingchun-huliang.md)。

## 自动化边界与已知限制

- 活动复用小蜜蜂主账号登录态，**没有独立的活动登录页**。起点是“小蜜蜂已登录，活动页在前台”。
- 主账号登录、验证码、切换账号不在项目范围内；项目不保存账号密码、Cookie、Token、签名头或设备 ID。
- Android 的一次性任务里，加入社团、看视频已纳入 preset；学生认证仍是手动步骤。`status` 会显示它们的状态。
- Android 的发布笔记流程依赖首页 AI 入口和聊天记录中仍保留“欢迎参加……点击查看>”卡片；如果清空了该聊天记录，需要重新发送关键词生成活动卡片。
- Android 的底部按钮依赖 758×1348 的实测布局；App 升级、应用宝分辨率/DPI 改变、或界面调整后需要重新校准 preset。
- App 版本更新会改变控件文案或层级；先运行 `doctor`、`status` 和 `--dry-run`。
- 笔记和聊天是公开或社交操作。确认内容、可见范围和账号影响后再加 `--yes`。
- 加入社团会进入群聊；已有账号中该任务已完成时，preset 会自动跳过。

## AI agent 用法

项目提供 [SKILL.md](SKILL.md)，本地 agent 可按其中的流程调用：

- 先读 `platform`、`doctor --json` 和 `status --json`
- `run --dry-run` 查看步骤
- 公开操作需要用户确认后再加 `--yes`
- 报告实际执行的步骤、跳过原因和积分变化，不编造积分

## 测试

不连接设备也能运行离线测试：

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

CI 在 Ubuntu / Windows / macOS 和多个 Python 版本上运行同一组测试。设备相关的 `doctor`、`status` 和 `run` 需要真实的 iPhone+WDA 或应用宝 Android 环境；CI 不覆盖。

## 开发

- Python 代码在 `src/mifeng_runner/`
- iOS / Android preset 在 `src/mifeng_runner/presets/`
- Android 剪贴板桥源码和构建脚本在 `android-helper/`
- 抓包得到的接口线索在 [docs/qingchun-huliang.md](docs/qingchun-huliang.md)
- 项目结构、隐私边界见 [docs/ai-agents.md](docs/ai-agents.md)

## 许可

MIT，见 [LICENSE](LICENSE)。
