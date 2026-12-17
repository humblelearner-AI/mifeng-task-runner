# 给 AI Agent 的使用说明

本项目把 iPhone WDA 和 Windows/应用宝 Android 界面操作封装成稳定的 CLI，并提供机器可读的 JSON 输出。具备本地命令执行能力的 AI agent 可以按下面的顺序使用。

## 1. 读取项目

- 阅读 [README.md](../README.md)、[RISK.md](../RISK.md) 和本文件。
- 确认当前用户同意在你的帮助下，用其自己的账号执行活动任务。
- 不要把抓包、日志、token、UDID、姓名、学号或学校信息写入公开回答或仓库。

## 2. 检查环境

```powershell
mifeng-runner doctor --json
```

解析 JSON 的 `ok`、`platform` 和 `checks`：

- iPhone：`python>=3.11`、`pymobiledevice3`、`iphone-connected`、`wda`、`app` 为必需项。
- Windows/应用宝：`python>=3.11`、`adb`、`android-device`、`app`、`virtual-display`、`clipboard-bridge` 为必需项。
- `activity-page` 是可选检查；为 false 时，请用户在对应设备上打开青春护粮活动页。Android 必须保持应用窗口在前台。

如果失败，参考 [environment.md](environment.md) 完成 USB 信任、开发者模式、WDA 启动，或检查应用宝、ADB、虚拟显示和应用版本。

## 3. 初始化配置

```powershell
mifeng-runner init --platform auto --json
# 或明确指定：
mifeng-runner init --platform android --json
mifeng-runner init --platform ios --json
```

生成的 `config.toml` 包含平台、设备 ID/serial 和示例文案。多设备时让用户确认对应设备。Android 需要 App **2.87.0 或更新**。

## 4. 读取状态

用户将设备停在活动页后（Android 需要保持应用宝里的小蜜蜂窗口在前台）：

```powershell
mifeng-runner status --json
```

读取 `score`、`remaining`、`tasks`。如果 `on_activity_page` 为 false，提示用户打开活动页，不要猜测积分。

## 5. 列任务与预演

```powershell
mifeng-runner list --json
mifeng-runner run publish_note --dry-run
```

`list` 中的 `manual: true` 任务由用户手动完成。

## 6. 执行与确认

**公开操作需要用户确认。** `publish_note`、`chat`、`join_club` 都带 `confirm: true`：

1. 把将发布的文本（`config.toml` 中的 `note_text` 或 `chat_text`）给用户确认；
2. 说明该操作会公开发布、写入聊天记录或加入群聊；
3. 用户同意后加 `--yes`。

示例：

```powershell
mifeng-runner run publish_note --yes --json
mifeng-runner run chat --yes --json
```

每日任务顺序执行：

```powershell
mifeng-runner daily --yes --json
```

`daily` 先发笔记再聊天。iPhone preset 的聊天结束后页面停在聊天页，第二天需要用户重新打开活动页；Android preset 会在每个任务后回到活动页。每次运行前都用 `status --json` 确认活动页和积分，不要假设页面状态。

## 7. 学生认证

```powershell
mifeng-runner run student_auth
```

该命令只返回手动步骤。需要用户本人提供学校、学生卡/学生证照片或完成学信网学籍认证；AI 不要索取证件照片或代替用户提交身份材料。

## 8. 计划

```powershell
mifeng-runner plan --score 13 --auth pending --json
```

结果中的 `days_including_today` 和 `finish_date` 按当前配置的每日积分计算。规则变化时以 App 页面为准。

## 9. MCP 与纯 HTTP

v0.2.0 的集成接口是 CLI + JSON + SKILL.md。具备 shell 工具或可以运行本地命令的 AI agent 可以直接使用。支持 MCP 的客户端可以把 `mifeng-runner` CLI 包装成 MCP 工具；仓库暂未附带 MCP server。

两条设备路线都使用 UI 自动化。抓包研究笔记中的 HTTP 接口请求体存在加密，请求头存在签名；它们没有进入 v0.1.0/v0.2.0 的执行路径，避免把不稳定的协议细节误当成可调用 API。
