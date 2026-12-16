import unittest

from mifeng_runner.status import has_action, parse_activity_status
from mifeng_runner.workflow import load_preset, render_template


ACTIVITY_LABEL = (
    "小蜜蜂示例账号 当前积分 10 参与证明 需达到积分要求 去领取 样例 "
    "达到40积分，还差30分 积分任务 任务进度，每天0点重置 "
    "加入“光盘节粮行动”社团 加入社团，可获得2分 +2 积分 已完成 "
    "完成学生认证 完成学生认证可获得3积分，每人1次 +3 积分 去认证 "
    "在社团发布一篇节粮爱粮笔记 发布1篇笔记可获得3积分，每日1次 +3 积分 去发布 "
    "观看学习视频笔记 观看1个视频可获得5积分，每人1次 +5 积分 已完成 "
    "和龙虾聊聊，记录今日饮食 拍照或文字描述任意一餐，估算热量和营养成分并计入卡路里账本，可获得3积分，每日1次 +3 积分 已完成"
)


def item(label: str) -> dict:
    return {"label": label, "name": label, "value": label, "visible": "true"}


class StatusTests(unittest.TestCase):
    def test_parse_activity_status(self):
        preset = load_preset("qingchun-huliang")
        state = parse_activity_status([item(ACTIVITY_LABEL)], preset)
        self.assertTrue(state["on_activity_page"])
        self.assertEqual(state["score"], 10)
        self.assertEqual(state["remaining"], 30)
        self.assertEqual(state["tasks"]["join_club"]["status"], "done")
        self.assertEqual(state["tasks"]["student_auth"]["status"], "todo")
        self.assertEqual(state["tasks"]["publish_note"]["status"], "todo")
        self.assertEqual(state["tasks"]["watch_video"]["status"], "done")
        self.assertEqual(state["tasks"]["chat"]["status"], "done")

    def test_has_action_uses_exact_button_name(self):
        items = [{"name": "去发布", "label": "去发布"}]
        self.assertTrue(has_action(items, "去发布"))
        self.assertFalse(has_action(items, "发布"))

    def test_template_variables(self):
        self.assertEqual(
            render_template("hello ${note_text}", {"note_text": "节粮"}),
            "hello 节粮",
        )


if __name__ == "__main__":
    unittest.main()
