"""Declarative UI workflows and preset loading for iPhone and Android."""

from __future__ import annotations

import importlib.resources
import re
import sys
import time
import tomllib
from pathlib import Path
from typing import Any, Callable

from .errors import RunnerError
from .status import has_action, parse_activity_status, screen_contains

PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")


def load_preset(name_or_path: str) -> dict[str, Any]:
    """Load a preset from a file path or the package's presets directory."""
    candidate = Path(name_or_path).expanduser()
    if candidate.exists() and candidate.is_file():
        with candidate.open("rb") as f:
            return tomllib.load(f)

    filename = name_or_path if name_or_path.endswith(".toml") else f"{name_or_path}.toml"
    resource = importlib.resources.files("mifeng_runner").joinpath("presets", filename)
    try:
        text = resource.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise RunnerError(f"没有找到 preset: {name_or_path}") from exc
    return tomllib.loads(text)


def render_template(text: str, content: dict[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        value = content.get(key)
        if value is None:
            raise RunnerError(f"preset 引用了没有配置的变量: ${{{key}}}")
        return str(value)

    return PLACEHOLDER_RE.sub(replace, text)


class WorkflowRunner:
    """Execute task steps from a preset against a WDA-connected device."""

    def __init__(
        self,
        wda: Any,
        config: dict[str, Any],
        preset: dict[str, Any],
        *,
        log: Callable[[str], None] | None = None,
    ) -> None:
        self.wda = wda
        self.client = wda
        self.platform = str(config.get("platform", "ios")).lower()
        self.config = config
        self.preset = preset
        self.content = config.get("content", {})
        self.settle = float(config.get("run", {}).get("settle_seconds", 2.0))
        self.return_attempts = int(config.get("run", {}).get("return_attempts", 6))
        self.log = log or (lambda message: print(message, flush=True))

    @property
    def tasks(self) -> dict[str, Any]:
        return self.preset.get("tasks", {})

    def _is_activity_page(self, items: list[dict[str, Any]]) -> bool:
        return bool(parse_activity_status(items, self.preset).get("on_activity_page"))

    def _wait_for_text(self, text: str, timeout: float) -> None:
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            items = self.wda.list_items()
            if screen_contains(items, text):
                return
            if time.monotonic() >= deadline:
                raise RunnerError(f"等待界面文字超时: {text}")
            time.sleep(1.0)

    def _has_named_button(self, items: list[dict[str, Any]], name: str) -> bool:
        return any(
            item.get("name") == name or item.get("label") == name for item in items
        )

    def return_to_activity(self) -> None:
        """Back out of nested task pages until the activity page is visible."""
        for _ in range(max(1, self.return_attempts)):
            items = self.wda.list_items()
            if self._is_activity_page(items):
                return

            if self.platform == "android" and hasattr(self.wda, "back"):
                self.wda.back()
                time.sleep(self.settle)
                continue

            tapped = False
            for candidate in (
                "profile_secondary_back_button",
                "nav item back black",
                "返回",
            ):
                if self._has_named_button(items, candidate):
                    self.wda.tap(candidate, using="name")
                    tapped = True
                    break

            if not tapped:
                # The club page in the tested app version only responds to the
                # system interactive-pop gesture at the left edge.
                self.wda.swipe(1, 420, 300, 420, duration=0.35)

            time.sleep(self.settle)

        items = self.wda.list_items()
        if self._is_activity_page(items):
            return
        raise RunnerError("回到了活动页之外，请手动打开 青春护粮 活动页后重试")

    def _confirm_if_needed(self, task: dict[str, Any], yes: bool) -> None:
        if not task.get("confirm") or yes:
            return
        if not sys.stdin.isatty():
            raise RunnerError(
                "该任务会公开发帖、发送聊天消息或加入群聊，需要在命令后加 --yes 确认。"
            )
        name = task.get("name", "当前任务")
        answer = input(f"将执行“{name}”，该操作会影响账号内容。继续？[y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            raise RunnerError("用户取消了任务")

    def _execute_step(self, step: dict[str, Any]) -> None:
        action = str(step.get("action", "")).strip()
        if action == "tap":
            selector = render_template(str(step.get("selector", "")), self.content)
            using = str(step.get("using", "name"))
            x_ratio = float(step.get("x_ratio", 0.5))
            y_ratio = float(step.get("y_ratio", 0.5))
            self.log(f"tap [{using}] {selector}")
            try:
                self.wda.tap(
                    selector,
                    using=using,
                    x_ratio=x_ratio,
                    y_ratio=y_ratio,
                )
            except RunnerError:
                if step.get("required", True):
                    raise
                self.log(f"可选元素未找到，跳过: {selector}")
                return
            time.sleep(self.settle)
        elif action == "tap_xy":
            if not hasattr(self.wda, "tap_xy"):
                raise RunnerError("当前平台不支持 tap_xy 步骤")
            x_ratio = float(step.get("x", 0.5))
            y_ratio = float(step.get("y", 0.5))
            self.log(f"tap_xy {x_ratio:.3f},{y_ratio:.3f}")
            self.wda.tap_xy(x_ratio, y_ratio)
            time.sleep(self.settle)
        elif action == "go_home":
            method = getattr(self.wda, "go_home", None)
            if not callable(method):
                raise RunnerError("当前平台不支持 go_home 步骤")
            self.log("go home")
            method(max_attempts=int(step.get("max_attempts", 6)))
        elif action == "scroll_to_text":
            method = getattr(self.wda, "scroll_to_text", None)
            if not callable(method):
                raise RunnerError("当前平台不支持 scroll_to_text 步骤")
            text = render_template(str(step.get("text", "")), self.content)
            direction = str(step.get("direction", "up"))
            max_swipes = int(step.get("max_swipes", 6))
            required = bool(step.get("required", True))
            self.log(f"scroll_to_text {text!r} ({direction})")
            method(
                text,
                direction=direction,
                max_swipes=max_swipes,
                required=required,
            )
        elif action == "ensure_hive":
            method = getattr(self.wda, "ensure_hive", None)
            if not callable(method):
                raise RunnerError("当前平台不支持 ensure_hive 步骤")
            hive = str(step.get("hive", "社团"))
            self.log(f"ensure hive {hive}")
            method(hive)
        elif action == "tap_task_action":
            method = getattr(self.wda, "tap_task_action", None)
            if not callable(method):
                raise RunnerError("当前平台不支持 tap_task_action 步骤")
            task_id = str(step.get("task_id", "")).strip()
            target = str(step.get("action_text", "")).strip()
            if not target and task_id:
                target = str(self.tasks.get(task_id, {}).get("action_text", "")).strip()
            target = render_template(target, self.content)
            action_texts = [
                str(task.get("action_text", "")).strip()
                for task in self.tasks.values()
                if str(task.get("action_text", "")).strip()
            ]
            if not target:
                raise RunnerError("tap_task_action 步骤缺少 task_id 或 action_text")
            self.log(f"tap task action {target}")
            method(action_texts, target)
            time.sleep(self.settle)
        elif action == "tap_chat_activity_link":
            method = getattr(self.wda, "tap_chat_activity_link", None)
            if not callable(method):
                raise RunnerError("当前平台不支持 tap_chat_activity_link 步骤")
            self.log("tap chat activity link")
            method()
            time.sleep(self.settle)
        elif action == "press_back":
            method = getattr(self.wda, "back", None)
            if not callable(method):
                raise RunnerError("当前平台不支持 press_back 步骤")
            method()
            time.sleep(self.settle)
        elif action == "type":
            text = render_template(str(step.get("text", "")), self.content)
            if not text:
                raise RunnerError("type 步骤的文本为空，请检查配置中的 content")
            self.log(f"type ({len(text)} chars)")
            self.wda.type_text(text)
            time.sleep(self.settle)
        elif action == "sleep":
            seconds = float(step.get("seconds", 1.0))
            time.sleep(max(0.0, seconds))
        elif action == "wait_text":
            text = render_template(str(step.get("text", "")), self.content)
            timeout = float(step.get("timeout", 15.0))
            self.log(f"wait text {text!r} (timeout {timeout:g}s)")
            self._wait_for_text(text, timeout)
        elif action == "assert_text":
            text = render_template(str(step.get("text", "")), self.content)
            if not screen_contains(self.wda.list_items(), text):
                raise RunnerError(f"当前界面没有出现预期文字: {text}")
        elif action == "swipe":
            start_x = int(step.get("start_x", 200))
            start_y = int(step.get("start_y", 700))
            end_x = int(step.get("end_x", 200))
            end_y = int(step.get("end_y", 200))
            duration = float(step.get("duration", 0.35))
            self.log(f"swipe {start_x},{start_y} -> {end_x},{end_y}")
            self.wda.swipe(
                start_x, start_y, end_x, end_y, duration=duration
            )
            time.sleep(self.settle)
        elif action == "back_to_activity":
            self.log("return to activity page")
            self.return_to_activity()
        else:
            raise RunnerError(f"不支持的步骤类型: {action}")

    def run_task(
        self,
        task_id: str,
        *,
        yes: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        task = self.tasks.get(task_id)
        if not isinstance(task, dict):
            raise RunnerError(f"未知任务: {task_id}")

        if task.get("manual"):
            return {
                "task_id": task_id,
                "name": task.get("name", ""),
                "status": "manual",
                "instructions": list(task.get("manual_steps", [])),
            }

        if dry_run:
            return {
                "task_id": task_id,
                "name": task.get("name", ""),
                "status": "dry-run",
                "confirm": bool(task.get("confirm", False)),
                "steps": list(task.get("steps", [])),
            }

        items = self.wda.list_items()
        if not self._is_activity_page(items):
            raise RunnerError("请先把手机停在 青春护粮 活动页，并保持屏幕常亮，再运行任务。")

        action_text = str(task.get("action_text", "")).strip()
        if action_text and not has_action(items, action_text):
            if self.platform == "android" and hasattr(self.wda, "scroll_to_text"):
                # The Android activity page virtualises the task list below
                # the introduction.  Scroll it into view before deciding that
                # the task has already been completed.
                self.wda.scroll_to_text(
                    action_text,
                    direction="up",
                    max_swipes=int(self.config.get("run", {}).get("scroll_swipes", 6)),
                    required=False,
                )
                items = self.wda.list_items()
            if not has_action(items, action_text):
                return {
                    "task_id": task_id,
                    "name": task.get("name", ""),
                    "status": "skipped",
                    "reason": (
                        f"屏幕上没有找到“{action_text}”按钮。任务可能已完成，"
                        "或者活动页的文案已经变化。"
                    ),
                }

        self._confirm_if_needed(task, yes)

        for index, step in enumerate(task.get("steps", []), start=1):
            self.log(f"[{task_id} {index}] {step.get('action', '?')}")
            self._execute_step(step)

        result: dict[str, Any] = {
            "task_id": task_id,
            "name": task.get("name", ""),
            "status": "executed",
        }
        try:
            items = self.wda.list_items()
            parsed = parse_activity_status(items, self.preset)
            result["on_activity_page"] = parsed.get("on_activity_page", False)
            if parsed.get("on_activity_page"):
                result["score"] = parsed.get("score")
                result["remaining"] = parsed.get("remaining")
        except RunnerError:
            result["on_activity_page"] = False
        return result
