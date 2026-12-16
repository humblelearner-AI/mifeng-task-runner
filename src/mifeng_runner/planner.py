"""Point-goal planning for daily and one-time activity tasks."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any


def build_plan(
    current_score: int,
    *,
    goal_points: int = 40,
    daily_points: int = 6,
    student_auth: str = "pending",
    student_auth_points: int = 3,
    today: date | None = None,
) -> dict[str, Any]:
    """Project the score after today, then apply daily points once per day.

    current_score is the score after today's already-completed tasks. If
    student_auth == "pending", the one-time student-auth points are added to
    today's total. The daily points are then added from tomorrow onward.
    """
    if daily_points <= 0:
        raise ValueError("daily_points must be positive")
    if current_score < 0:
        raise ValueError("current_score must be non-negative")

    today = today or date.today()
    mode = student_auth.lower()
    if mode not in {"pending", "done", "skip"}:
        raise ValueError("student_auth must be pending, done, or skip")

    added_auth = student_auth_points if mode == "pending" else 0
    today_total = current_score + added_auth
    schedule: list[dict[str, Any]] = [
        {
            "day": 1,
            "date": today.isoformat(),
            "label": "今天",
            "points_added": added_auth,
            "projected_score": today_total,
            "note": (
                f"补学生认证 +{added_auth}"
                if mode == "pending"
                else "今天不再增加学生认证积分"
            ),
        }
    ]

    day_offset = 0
    projected = today_total
    while projected < goal_points:
        day_offset += 1
        projected += daily_points
        schedule.append(
            {
                "day": day_offset + 1,
                "date": (today + timedelta(days=day_offset)).isoformat(),
                "label": f"第 {day_offset + 1} 天",
                "points_added": daily_points,
                "projected_score": projected,
                "note": "完成当日任务",
            }
        )

    return {
        "current_score": current_score,
        "today_projected_score": today_total,
        "goal_points": goal_points,
        "daily_points": daily_points,
        "student_auth_mode": mode,
        "days_including_today": len(schedule),
        "additional_days_after_today": len(schedule) - 1,
        "finish_date": schedule[-1]["date"],
        "schedule": schedule,
    }
