---
name: mifeng-task-runner
description: Use iPhone WebDriverAgent or Windows 应用宝/Android ADB to automate task activities in 网易小蜜蜂. The v0.3.0 presets cover 青春护粮: check points, daily publish-note and AI-chat tasks, plus join-club and watch-video one-time tasks on both platforms. Student authentication stays manual.
---

# 网易小蜜蜂活动自动化

Use this skill when the user wants to run the 青春护粮 activity or adapt the same workflow to another task activity in 网易小蜜蜂. Pick the backend from the user's environment: iPhone WDA or Windows / 应用宝 (Androws, Android 13).

## Ground rules

1. Read `RISK.md` before executing actions. Tell the user that automation may affect their account and that public actions leave visible records.
2. Use only the user's own account and their own paired device or their own Windows 应用宝 instance.
3. Ask the user to open the 青春护粮 activity page. The activity uses the 网易小蜜蜂 main account session; it has no separate login page.
4. Never ask for or store account passwords, SMS codes, cookies, tokens, or signing headers.
5. Student authentication stays manual. Do not request ID-card or student-card photos through this project.
6. `publish_note`, `chat`, and `join_club` are public or social actions. Show the exact text and impact to the user, obtain explicit approval, then pass `--yes`.
7. Prefer `--dry-run` and `--json` first. Do not invent points or claim rewards before checking `status`.

## Required environment

### iPhone / WDA

- Python 3.11+
- `pymobiledevice3` (tested 11.77.5)
- USB-connected, unlocked iPhone that trusts the host
- WebDriverAgent running on the phone (default port 8100)
- 网易小蜜蜂 iOS 2.84.0 installed and logged in

### Windows / 应用宝

- Windows 10/11, Python 3.11+
- 应用宝电脑版 (Tencent Androws), Android 13
- 网易小蜜蜂 Android **2.87.0 or newer** installed and logged in (2.31.0 has no activity entry)
- `adb` in PATH or in `device.adb_path`; device serial normally `127.0.0.1:5555`
- App window visible in 应用宝; activity page frontmost for `status` / `run`

## Initialize

Let `init --platform auto` select Android when an ADB device is present; otherwise it generates the iPhone config. Explicit selection is clearer:

```powershell
mifeng-runner init --platform android
# or
mifeng-runner init --platform ios
```

Then:

```powershell
mifeng-runner doctor --json
mifeng-runner list --json
mifeng-runner status --json
```

If `status` reports `on_activity_page: false`, ask the user to open the 青春护粮 page and run `status` again. Android users must keep the app foreground. `doctor` can auto-detect a virtual display and optionally foreground the Androws app through `AndrowsLauncher.exe`.

## Preview and execute

```powershell
mifeng-runner run publish_note --dry-run
# Show config.toml content.note_text to the user and get approval.
mifeng-runner run publish_note --yes --json
mifeng-runner run chat --dry-run
# Show content.chat_text and confirm public chat impact.
mifeng-runner run chat --yes --json
mifeng-runner daily --dry-run
mifeng-runner daily --yes --json
mifeng-runner run join_club --dry-run
# Confirm group membership impact, then:
mifeng-runner run join_club --yes --json
mifeng-runner run watch_video --yes --json
```

`run` skips a task when its action button is absent. On iOS that usually means 已完成; on Android 2.87 the action button disappears without an 已完成 label. Report the skip reason instead of retrying blindly.

Android notes:

- Daily tasks are `publish_note` and `chat`; both platforms also automate the one-time `join_club` and `watch_video`. `student_auth` remains manual.
- `publish_note` uses 首页 `+` → `写文字` → `写想法` → publish card → “社团” hive. After posting it uses the home AI entry and the persistent 活动 card in chat to return to the activity page.
- `chat` fills the input with Chinese via a clipboard bridge, opens the emoji panel to reveal the send button, sends, waits, and backs out to the activity page.
- Android task-state is tied to app 2.87.0 and a 758×1348 layout. When App/UI changes, verify selectors with `status --json` and use `--dry-run` before execution.
- `--yes` is still required for public notes and chat messages. Do not forward a yes from an earlier turn to new content without showing the content.

## Planning

```powershell
mifeng-runner plan --score <current_score> --auth pending --json
```

For 青春护粮, daily publish-note + chat yields 6 points/day. The plan command accounts for the 40-point goal and whether student authentication remains available.

## Manual student authentication

`mifeng-runner run student_auth` returns manual steps. The user selects the school, uploads an in-school student card or student ID, or uses 学信网学籍认证, then submits for review.

## Output expectations for the agent

- Report the platform, environment result, and current score.
- Before public actions, quote the exact text and ask for confirmation.
- After execution, report skipped tasks, current score if available, and any selector/version mismatch.
- Do not put user UDID, ADB serial, session data, chat content, or screenshots into a public repository or answer.
