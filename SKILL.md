---
name: mifeng-task-runner
description: Use an iPhone WebDriverAgent connection to automate task activities in the 网易小蜜蜂 iOS app. The v0.1.0 example preset covers 青春护粮: check points, join the club, watch the learning video, send a meal log to AI chat, and publish a club note. Student authentication stays manual.
---

# 网易小蜜蜂活动自动化

Use this skill when the user wants to run the 青春护粮 activity or adapt the same iPhone WDA workflow to another task activity in 网易小蜜蜂.

## Ground rules

1. Read `RISK.md` before executing actions. Tell the user that automation may affect their account and that public actions leave visible records.
2. Use only the user's own account and their own paired iPhone.
3. Ask the user to open the 青春护粮 activity page on the phone. The activity uses the 网易小蜜蜂 main account session; it has no separate login page.
4. Never ask for or store account passwords, SMS codes, cookies, tokens, or signing headers.
5. Student authentication stays manual. Do not request ID-card or student-card photos through this project.
6. `publish_note`, `chat`, and `join_club` are public or social actions. Show the exact text and impact to the user, obtain explicit approval, then pass `--yes`.
7. Prefer `--dry-run` and `--json` first. Do not invent points or claim rewards before checking `status`.

## Required environment

- Python 3.11+
- `pymobiledevice3` (tested 11.77.5)
- A USB-connected, unlocked iPhone that trusts the host
- WebDriverAgent running on the phone, default port 8100
- 网易小蜜蜂 app installed and logged in; tested with iOS app 2.84.0

## Workflow

Run from the project directory:

```powershell
mifeng-runner doctor --json
mifeng-runner init --json
mifeng-runner list --json
mifeng-runner status --json
```

If `doctor` fails because WDA is not ready, stop and guide the user through `docs/environment.md`. If `status` reports `on_activity_page: false`, ask the user to open the 青春护粮 page and run `status` again.

Preview and execute tasks:

```powershell
mifeng-runner run watch_video --dry-run
mifeng-runner run watch_video --json
mifeng-runner run publish_note --dry-run
# Show config.toml content.note_text to the user and get approval.
mifeng-runner run publish_note --yes --json
mifeng-runner daily --dry-run
# Show content.chat_text and confirm public chat impact.
mifeng-runner daily --yes --json
```

`run` skips a task when its action button is absent, which usually means the task was already completed or the UI text changed. Report the skip reason instead of retrying blindly.

Check the score with `status --json` after tasks that return to the activity page. After `chat`, the app stays in the chat page; ask the user to reopen the activity page before checking status again.

## Planning

```powershell
mifeng-runner plan --score <current_score> --auth pending --json
```

With the example activity, 16 points after today and 6 points per day afterward reaches 40 in 5 days including today. Without student authentication, expect 6 calendar days including today. Treat these as estimates based on the current task page.

## Manual student authentication

`mifeng-runner run student_auth` returns manual steps. The user selects the school, uploads an in-school student card or student ID, or uses 学信网学籍认证, then submits for review.

## Output expectations for the agent

- Report the environment result and current score.
- Before public actions, quote the exact text and ask for confirmation.
- After execution, report skipped tasks, current score if available, and any selector/version mismatch.
- Do not put user UDID, session data, chat content, or screenshots into a public repository or answer.
