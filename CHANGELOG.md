# Changelog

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
