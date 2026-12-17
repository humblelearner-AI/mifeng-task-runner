# Changelog

## 0.3.0 — 2026-12-17

- Completed the Android preset's one-time tasks: `join_club` (+2) and `watch_video` (+5), tested on a fresh 网易小蜜蜂 account.
- Added screenshot-based task-button detection for controls below the 758-px Android accessibility clip, using the ordered pending action labels to map to dark pill buttons.
- Added screenshot-based activity-card detection in the AI chat; the “欢迎参加…点击查看>” link can now be opened even when its accessibility bounds are clipped.
- Fixed `ensure_hive`: waits for the hive selector to open and close instead of accepting a zero-bounds label, and retries the carousel selection.
- New-account results: account A completed join club +2, watch video +5, chat +3, publish note +3 = 13 points; account B then passed CLI end-to-end `join_club` +2 and `watch_video` +5 (0 → 7). Student authentication remains manual.
- Added `pillow>=10`; updated Android docs, README, SKILL, and offline tests.

## 0.2.0 — 2026-12-17

- Added a Windows / 应用宝电脑版 (Tencent Androws, Android 13) ADB UI backend.
- Added `android` platform detection to `init`, `doctor`, `status`, `run`, and `daily`.
- Added `qingchun-huliang-android` preset; daily `publish_note` and `chat` tested on 网易小蜜蜂 2.87.0:
  - publish a text-card note via 首页 `+` → `写文字` → `写想法` → “社团”蜂巢
  - send a meal log through the AI chat input and wait for the reply
- Added `android-helper/shell/ClipboardSetter.java` and bundled DEX for Chinese text input through the system clipboard.
- Added automatic virtual-display detection, Androws foregrounding, hidden completed-task inference, and Android workflow steps (`tap_xy`, `go_home`, `scroll_to_text`, `ensure_hive`).
- Documented Android limitations: one-time tasks and student authentication remain manual; layout is calibrated to 758×1348.
- Added offline Android parser, preset, and config tests.

## 0.1.0 — 2026-12-16

- Initial public beta for iPhone WDA automation.
- Added `doctor`, `init`, `status`, `list`, `run`, `daily`, and `plan` commands.
- Added the `qingchun-huliang` preset covering join club, watch video, AI chat meal log, and publish note.
- Student authentication is documented as a manual step.
- Added environment matrix, risk notice, privacy/security notes, agent instructions, and offline unit tests.
