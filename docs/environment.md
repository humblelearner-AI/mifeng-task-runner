# 环境与适配说明

## 1. 已验证环境

2026-12-17 的 Windows / 应用宝实测环境：

| 组件 | 版本/形态 |
|---|---|
| 电脑 | Windows 11，Python 3.12.10 |
| Android 运行时 | 应用宝电脑版（Tencent Androws），Android 13 / SDK 33 |
| ADB | Android Debug Bridge 1.0.41（scrcpy 附带），设备 `127.0.0.1:5555` |
| 网易小蜜蜂 | Android 2.87.0；从 2.31.0 覆盖升级 |
| 虚拟显示 | 758×1348，活动页所在显示由窗口状态自动发现 |
| 文本输入 | adb shell + IClipboard 剪贴板桥 + KEYCODE_PASTE |
| 验证结果 | 已有账号：聊天 +3、社团蜂巢笔记 +3（16 → 22）；新账号 A：加入社团 +2、看视频 +5、聊天 +3、发笔记 +3（0 → 13）；新账号 B：CLI 端到端 `join_club` +2、`watch_video` +5（0 → 7） |

2026-12-16 的 iPhone 实测环境：

| 组件 | 版本/形态 |
|---|---|
| 电脑 | Windows 11，Python 3.12.10 |
| Python 包 | pymobiledevice3 11.77.5 |
| iPhone | iPhone15,4（iPhone 15 系列） |
| iOS | 27.2.1 |
| WDA | WebDriverAgent 16.15.2，已运行并监听默认端口 8100 |
| 网易小蜜蜂 | iOS 2.84.0，Build 995 |
| 界面语言 | 简体中文（zh-CN） |
| 连接 | USB，设备解锁并已信任电脑 |
| 代理/CA | UI 自动化不需要；研究接口时曾用 mitmproxy |

## 2. 兼容矩阵

| 平台 | 状态 | 说明 |
|---|---|---|
| Windows 10/11 | 已实测 | 需要 Apple Mobile Device Service（安装 Apple Devices 或 iTunes 组件） |
| macOS | 代码路径预期可用 | 需要可用的 usbmuxd/WDA；未在本次实测 |
| Linux | 代码路径预期可用 | 需要 usbmuxd 与可用的 WDA；未在本次实测 |
| iPhone / iOS 18+ | 已实测 iOS 27.2.1 | 示例 App 的最低系统要求为 iOS 18.0；其他系统需验证 WDA |
| Android / 应用宝电脑版 | 已适配每日任务和一次性任务 | Android 13，网易小蜜蜂 2.87.0；发笔记、聊天、加入社团、看视频已实测，学生认证为手动 |
| 中文界面 | 已实测 | preset 使用中文 accessibility 文案 |
| 英文/其他语言界面 | 需要适配 | 复制 preset 并改为对应语言的控件文本 |

代码本身使用标准库的 `subprocess`、`tomllib` 和 pathlib，因此没有 Windows 专有 API。设备、WDA 和 pymobiledevice3 的可用性决定了实际能否运行。

## 3. 手机端准备

1. 安装网易小蜜蜂 iOS 版并登录你自己的账号。
2. 用 USB 数据线连接电脑，解锁手机，在弹窗中信任电脑。
3. 在 iPhone 上开启开发者模式和 USB 调试相关能力（iOS 的开发者模式位于“设置 → 隐私与安全性 → 开发者模式”）。
4. 安装并启动 WebDriverAgent，使 WDA 监听 8100 端口。
5. 在小蜜蜂 AI 对话中发送“青春护粮安”，点击活动回复里的链接，进入青春护粮活动页。
6. 保持屏幕点亮，关闭自动锁屏；建议暂时关闭通知，避免弹窗打断点击流程。

### 关于 WebDriverAgent

本项目不打包 WDA 二进制，也不代替 Apple 开发者签名。可用以下任一路径：

- 用 Appium 的 WebDriverAgent 项目构建并运行 Runner；
- 用 Xcode 构建 WebDriverAgentRunner 并在设备上运行；
- 使用你已有的 WDA 方案，只要 `pymobiledevice3` 能访问该设备的 8100 端口。

WDA 源码与构建说明见 Appium WebDriverAgent 项目：
https://github.com/appium/WebDriverAgent

启动后可这样检查：

```powershell
python -X utf8 -m pymobiledevice3 developer wda status
```

也可以直接使用本项目的统一检查：

```powershell
mifeng-runner doctor --json
```

## 4. 主机端准备

1. 安装 Python 3.11 或更高版本。
2. 创建虚拟环境并安装项目：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

3. 运行自检：

```powershell
mifeng-runner doctor --json
```

`doctor` 检查：

- Python 版本
- pymobiledevice3 版本
- usbmuxd 能看到的 iOS 设备
- WDA 是否 ready
- 配置里 bundle id 对应的 App 是否已安装
- 可选检查：当前是否停在活动页

## 5. 设备选择

默认配置：

```toml
[device]
udid = "auto"
wda_port = 8100
```

USB 只连接一台 iPhone 时可以保持 `auto`。连接多台时，用 `mifeng-runner doctor --json` 查看设备 UDID，然后写入：

```toml
[device]
udid = "00000000-0000000000000000"
```

不同设备的 UDID 不同，配置只在本机保存。

## 6. 网络与代理

- 正常运行 UI 自动化时，手机直接联网即可；不需要 HTTP 代理，不需要安装 CA 证书。
- 抓包代理会改变网络路径，HTTPS 直连 IP 的应用还可能出现证书不匹配，导致活动页加载失败。
- 需要抓包时，请先阅读 [RISK.md](../RISK.md) 的抓包章节；完成后移除证书和描述文件。
- 如果之前设过代理，请在“设置 → 无线局域网 → 当前网络 → 配置代理”中选择“关闭”。

## 6.1 Windows / 应用宝 Android 准备

1. 安装应用宝电脑版，并在其中安装/更新网易小蜜蜂到 **2.87.0 或更新**。
2. 在应用宝中登录自己的小蜜蜂账号；活动复用小蜜蜂主账号，没有独立登录页。
3. 在首页底部 AI 对话框发送“青春护粮安”，点击“欢迎参加……点击查看>”进入活动页。
4. 确认 `adb devices` 能看到 `127.0.0.1:5555`。没有 `adb` 时，安装 scrcpy 或 Android platform-tools，并在 `config.toml` 的 `device.adb_path` 指定路径。
5. 初始化：

```powershell
mifeng-runner init --platform android
mifeng-runner doctor --json
```

Android 侧说明：

- `doctor` 检查 ADB、设备、App 版本、虚拟显示、剪贴板桥以及活动页（可选）。
- `serial = "auto"` 优先选择 `127.0.0.1:5555`；多设备时写入具体 serial。
- `display_id = "auto"` 从窗口状态找出 `com.netease.community` 所在的可见虚拟显示。
- 顶部/底部控件可能分别落在无障碍树之外；preset 的 `tap_xy` 步骤依赖 758×1348 的归一化坐标，分辨率或 DPI 变了需要校准。任务按钮额外用截图中的深色胶囊按钮顺序定位；聊天里的活动链接用蓝色文字位置定位，避免下半屏坐标缺失导致点击失败。
- 2.87.0 的每日任务按钮在完成后会直接消失，不显示“已完成”；preset 用 `completed_without_label = true` 识别。
- 文本输入通过 `android-helper/shell/ClipboardSetter.java` 的 DEX，以 adb shell 身份写系统剪贴板，再发 `KEYCODE_PASTE`；不需要 root 或额外 IME。
- 发笔记使用首页 `+` → `写文字` → `写想法`，在发布页选择“社团”蜂巢。发布后通过首页 AI 对话里的活动卡片返回活动页。
- Android preset 的每日任务是 `publish_note`、`chat`；一次性任务是 `join_club`、`watch_video`；`student_auth` 为手动步骤。新账号 A 实测加入社团、看视频、发笔记、聊天共 13 分；新账号 B 通过 CLI 端到端验证 `join_club`、`watch_video` 共 7 分。

## 7. 本地化与界面改版

示例 preset 的文字来自中文界面：

- `去加入`、`加入社团`、`加入群聊`
- `去观看`、`节粮微课堂，看一碗饭的学问多少`
- `去聊天`、`发消息`、`Send`
- `去发布`、`发社团笔记`、`写文字`、`写想法`、`完成`、`生成`、`确定`
- `publish_trends_bottom_publish_button`

App 更新后，文案和控件层级可能变化。适配方式：

1. 复制 `src/mifeng_runner/presets/qingchun-huliang.toml` 为新的 preset；
2. 用 `mifeng-runner status --json` 或 WDA 的 `list-items` 找到新的控件名称；
3. 修改 `selector`、`action_text` 或步骤；
4. 在 `config.toml` 的 `[activity] preset` 指向新文件路径；
5. 先运行 `mifeng-runner run <task> --dry-run`，再在真机上执行。

## 8. 已知边界

- 学生认证需要手动上传学生卡/学生证照片或走学信网认证。
- 活动登录复用小蜜蜂主账号；主账号登录与切换不在本项目内。
- 活动有结束日期，preset 会随活动结束而过期。
- 视频等待时间在 iOS preset 中为 60 秒，在 Android preset 中为 75 秒；App 版本变化时需按实际计分条件调整。
- 加入社团会进入群聊；如果群聊已经加入或社团状态变化，流程可能跳过或需要重新适配。
- 任务页必须在前台，且最好从顶部开始，才能稳定找到对应按钮。
- Android 的底部控件依赖 758×1348 的布局常数；App 更新、分辨率/DPI 或应用宝改版后需要重新校准确认坐标。
- Android 发布笔记返回活动页依赖聊天记录里的活动卡片；清空该聊天后需要重新发送关键词。
- v0.1.0/v0.2.0 都没有包含纯 HTTP 请求实现；请求体加密和 `X-NR-SIGN` 签名算法仍待研究。
