from datetime import date
import unittest

from mifeng_runner.planner import build_plan


class PlannerTests(unittest.TestCase):
    def test_with_student_auth_is_five_days_including_today(self):
        plan = build_plan(
            13,
            goal_points=40,
            daily_points=6,
            student_auth="pending",
            student_auth_points=3,
            today=date(2026, 12, 16),
        )
        self.assertEqual(plan["today_projected_score"], 16)
        self.assertEqual(plan["days_including_today"], 5)
        self.assertEqual(plan["additional_days_after_today"], 4)
        self.assertEqual(plan["finish_date"], "2026-12-20")

    def test_without_student_auth_takes_one_extra_day(self):
        plan = build_plan(
            13,
            goal_points=40,
            daily_points=6,
            student_auth="skip",
            today=date(2026, 12, 16),
        )
        self.assertEqual(plan["today_projected_score"], 13)
        self.assertEqual(plan["days_including_today"], 6)
        self.assertEqual(plan["finish_date"], "2026-12-21")

    def test_already_at_goal(self):
        plan = build_plan(40, goal_points=40, daily_points=6, student_auth="skip")
        self.assertEqual(plan["days_including_today"], 1)


if __name__ == "__main__":
    unittest.main()
