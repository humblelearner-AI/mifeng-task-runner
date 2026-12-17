"""Configuration loading and defaults for mifeng-task-runner."""

from __future__ import annotations

import copy
import os
import tomllib
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "platform": "ios",
    "device": {
        "udid": "auto",
        "wda_port": 8100,
        "bundle_id": "com.netease.community",
        "wda_timeout": 20.0,
        # Windows / 应用宝 (Tencent Androws) Android settings.
        "adb_path": "adb",
        "serial": "auto",
        "package": "com.netease.community",
        "display_id": "auto",
        "adb_timeout": 60.0,
        "auto_focus": True,
        "androws_launcher": "auto",
        "androws_from": "2",
        "screen_width": 0,
        "screen_height": 0,
        "helper_dex": "auto",
    },
    "activity": {
        "preset": "qingchun-huliang",
        "activity_id": "TaskActivity-94dd095d9981",
    },
    "content": {
        "note_text": (
            "节粮爱粮，从我做起。今天也把饭吃干净了，减少浪费，"
            "珍惜每一粒粮食。#光盘节粮行动"
        ),
        "chat_text": (
            "早餐吃了2个鸡蛋、一杯牛奶和一个馒头，"
            "请帮我记录到今日饮食，估算一下热量。"
        ),
    },
    "run": {
        "settle_seconds": 2.0,
        "return_attempts": 6,
        "daily_tasks": ["publish_note", "chat"],
        "one_time_tasks": ["join_club", "watch_video"],
        "manual_tasks": ["student_auth"],
    },
}

CONFIG_TEMPLATE = """# mifeng-task-runner configuration (iPhone / WebDriverAgent)
# Keep this file local. It contains your own device UDID.

platform = "ios"

[device]
# "auto" picks the first USB iPhone reported by usbmuxd.
udid = "{udid}"
wda_port = 8100
# iOS bundle id of 网易小蜜蜂.
bundle_id = "com.netease.community"
wda_timeout = 20.0

[activity]
preset = "qingchun-huliang"
activity_id = "TaskActivity-94dd095d9981"

[content]
# A short note posted to the club. Edit this for your own words.
note_text = "{note_text}"
# A meal description sent to the in-app AI chat.
chat_text = "{chat_text}"

[run]
settle_seconds = 2.0
return_attempts = 6
# Tasks that can be run repeatedly after the midnight reset.
daily_tasks = ["publish_note", "chat"]
# Tasks flagged as one-per-person in the activity page.
one_time_tasks = ["join_club", "watch_video"]
# This task is left to the user because it needs a student-card photo or 学信网.
manual_tasks = ["student_auth"]
"""

CONFIG_TEMPLATE_ANDROID = """# mifeng-task-runner configuration (Windows / 应用宝 Androws, Android 13)
# Keep this file local.

platform = "android"

[device]
# Output of `adb devices`; "auto" prefers 127.0.0.1:5555.
serial = "{serial}"
package = "com.netease.community"
adb_path = "adb"
# The virtual display that hosts 网易小蜜蜂. "auto" detects it from window state.
display_id = "auto"
adb_timeout = 60.0
# Bring the Androws window forward before reading the UI tree (Windows only).
auto_focus = true
# Leave "auto" on a normal tencent Androws install.
androws_launcher = "auto"
androws_from = "2"
# Optional fallback if dumpsys display cannot be read.
screen_width = 0
screen_height = 0
helper_dex = "auto"

[activity]
preset = "qingchun-huliang-android"
activity_id = "TaskActivity-94dd095d9981"

[content]
# The text card is public. Edit this for your own words.
note_text = "{note_text}"
# Only Android's system clipboard bridge is used for Chinese text.
chat_text = "{chat_text}"

[run]
settle_seconds = 2.0
return_attempts = 8
scroll_swipes = 6
daily_tasks = ["publish_note", "chat"]
one_time_tasks = ["join_club", "watch_video"]
manual_tasks = ["student_auth"]
"""


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Return a recursive merge of base and override without mutating inputs."""
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def default_config() -> dict[str, Any]:
    return copy.deepcopy(DEFAULT_CONFIG)


def resolve_config_path(path: str | Path | None) -> Path:
    if path:
        return Path(path).expanduser()
    env = os.environ.get("MIFENG_RUNNER_CONFIG")
    if env:
        return Path(env).expanduser()
    cwd = Path.cwd() / "config.toml"
    if cwd.exists():
        return cwd
    return cwd


def load_config(path: str | Path | None = None) -> tuple[dict[str, Any], Path]:
    """Load TOML config, merging with defaults. Missing file yields defaults."""
    config_path = resolve_config_path(path)
    data: dict[str, Any] = {}
    if config_path.exists():
        with config_path.open("rb") as f:
            data = tomllib.load(f)
    return deep_merge(DEFAULT_CONFIG, data), config_path


def render_config_template(
    udid: str,
    *,
    platform: str = "ios",
    serial: str = "auto",
) -> str:
    defaults = DEFAULT_CONFIG
    values = {
        "udid": udid or "auto",
        "serial": serial or "auto",
        "note_text": defaults["content"]["note_text"],
        "chat_text": defaults["content"]["chat_text"],
    }
    if platform == "android":
        return CONFIG_TEMPLATE_ANDROID.format(**values)
    return CONFIG_TEMPLATE.format(**values)
