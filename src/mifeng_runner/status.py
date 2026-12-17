"""Parse activity state and UI elements without touching the network API."""

from __future__ import annotations

import re
from typing import Any, Iterable


def item_texts(item: dict[str, Any]) -> list[str]:
    values = []
    for key in ("label", "name", "value"):
        value = item.get(key)
        if isinstance(value, str) and value:
            values.append(value)
    return values


def visible_items(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [item for item in items if item.get("visible") != "false"]


def screen_text(items: Iterable[dict[str, Any]], *, visible_only: bool = True) -> str:
    source = visible_items(items) if visible_only else list(items)
    parts: list[str] = []
    for item in source:
        parts.extend(item_texts(item))
    return "\n".join(parts)


def screen_contains(items: Iterable[dict[str, Any]], needle: str) -> bool:
    if not needle:
        return False
    items_list = list(items)
    if needle in screen_text(items_list):
        return True
    return needle in screen_text(items_list, visible_only=False)


def has_action(items: Iterable[dict[str, Any]], action_text: str) -> bool:
    text = action_text.strip()
    if not text:
        return False
    for item in items:
        for candidate in (item.get("label"), item.get("name")):
            if isinstance(candidate, str) and candidate.strip() == text:
                return True
    return False


def parse_activity_status(items: list[dict[str, Any]], preset: dict[str, Any]) -> dict[str, Any]:
    """Extract score, remaining points and per-task status from WDA elements."""
    combined = screen_text(items)
    if "当前积分" not in combined:
        combined = screen_text(items, visible_only=False)

    score_match = re.search(r"当前积分\s*(\d+)", combined)
    if not score_match:
        hint = ""
        for item in items:
            label = item.get("label") or item.get("name")
            if isinstance(label, str) and label.strip():
                hint = label.strip()
                break
        return {
            "on_activity_page": False,
            "score": None,
            "remaining": None,
            "goal_points": int(preset.get("meta", {}).get("goal_points", 40)),
            "tasks": {},
            "hint": (
                "请先在手机上打开 青春护粮 活动页，再运行 status/run。"
                if hint
                else "当前屏幕没有识别到活动页。"
            ),
            "screen_hint": hint[:200],
        }

    score = int(score_match.group(1))
    remaining_match = re.search(r"还差\s*(\d+)\s*分", combined)
    goal = int(preset.get("meta", {}).get("goal_points", 40))
    remaining = int(remaining_match.group(1)) if remaining_match else max(0, goal - score)

    task_defs: dict[str, dict[str, Any]] = preset.get("tasks", {})
    completed_without_label = bool(
        preset.get("meta", {}).get("completed_without_label", False)
    )
    names = {task_id: str(task.get("name", "")) for task_id, task in task_defs.items()}
    positions: dict[str, int] = {}
    for task_id, name in names.items():
        if name:
            positions[task_id] = combined.find(name)

    ordered = sorted(
        ((pos, task_id) for task_id, pos in positions.items() if pos >= 0),
        key=lambda pair: pair[0],
    )
    tasks: dict[str, dict[str, Any]] = {}
    for index, (pos, task_id) in enumerate(ordered):
        end = ordered[index + 1][0] if index + 1 < len(ordered) else min(len(combined), pos + 220)
        segment = combined[pos:end]
        task = task_defs[task_id]
        action_text = str(task.get("action_text", "")).strip()
        if "已完成" in segment:
            state = "done"
        elif action_text and action_text in segment:
            state = "todo"
        elif completed_without_label and action_text:
            # Android 2.87 hides the daily action button after a task is done
            # instead of showing the "已完成" label.
            state = "done"
        else:
            state = "unknown"
        tasks[task_id] = {
            "name": task.get("name", ""),
            "points": int(task.get("points", 0)),
            "status": state,
            "kind": task.get("kind", "unknown"),
            "manual": bool(task.get("manual", False)),
        }

    # Include configured tasks that were not visible on this rendering.
    for task_id, task in task_defs.items():
        tasks.setdefault(
            task_id,
            {
                "name": task.get("name", ""),
                "points": int(task.get("points", 0)),
                "status": "unknown",
                "kind": task.get("kind", "unknown"),
                "manual": bool(task.get("manual", False)),
            },
        )

    return {
        "on_activity_page": True,
        "score": score,
        "remaining": remaining,
        "goal_points": goal,
        "tasks": tasks,
        "hint": "",
        "screen_hint": "",
    }
