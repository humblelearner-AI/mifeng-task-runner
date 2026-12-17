import tomllib
import unittest

from PIL import Image, ImageDraw

from mifeng_runner.android import AndroidClient, parse_ui_xml
from mifeng_runner.config import render_config_template
from mifeng_runner.errors import RunnerError
from mifeng_runner.status import parse_activity_status
from mifeng_runner.workflow import load_preset


ANDROID_XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="当前积分" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][200,80]" clickable="false" enabled="true" />
  <node text="22" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][100,40]" clickable="false" enabled="true" />
  <node text="达到40积分，还差18分" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][500,80]" clickable="false" enabled="true" />
  <node text="在社团发布一篇节粮爱粮笔记" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][400,80]" clickable="false" enabled="true" />
  <node text="去发布" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[620,720][680,750]" clickable="false" enabled="true" />
  <node text="和龙虾聊聊，记录今日饮食" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][400,80]" clickable="false" enabled="true" />
  <node text="加入“光盘节粮行动”社团" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][400,80]" clickable="false" enabled="true" />
  <node text="已完成" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][80,40]" clickable="false" enabled="true" />
  <node text="观看学习视频笔记" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][400,80]" clickable="false" enabled="true" />
  <node text="已完成" content-desc="" class="android.widget.TextView" package="com.netease.community" bounds="[0,0][80,40]" clickable="false" enabled="true" />
  <node text="返回" content-desc="返回" class="android.widget.ImageView" package="com.netease.community" bounds="[20,10][70,50]" clickable="true" enabled="true" />
</hierarchy>
"""


class AndroidParsingTests(unittest.TestCase):
    def test_parse_ui_xml_normalizes_bounds_and_text(self):
        items, package = parse_ui_xml(ANDROID_XML)
        self.assertEqual(package, "com.netease.community")
        button = next(item for item in items if item["text"] == "去发布")
        self.assertEqual(button["width"], 60)
        self.assertEqual(button["height"], 30)
        self.assertEqual(button["center_x"], 650)
        self.assertEqual(button["center_y"], 735)
        self.assertTrue(button["on_screen"])

    def test_parse_ui_xml_rejects_bad_xml(self):
        with self.assertRaises(RunnerError):
            parse_ui_xml("<hierarchy>")

    def test_android_preset_and_hidden_completed_button(self):
        preset = load_preset("qingchun-huliang-android")
        self.assertTrue(preset["meta"]["completed_without_label"])
        self.assertEqual(preset["meta"]["verified_app_version"], "2.87.0")
        self.assertIn("publish_note", preset["tasks"])
        self.assertIn("chat", preset["tasks"])

        items, _ = parse_ui_xml(ANDROID_XML)
        state = parse_activity_status(items, preset)
        self.assertTrue(state["on_activity_page"])
        self.assertEqual(state["score"], 22)
        self.assertEqual(state["remaining"], 18)
        self.assertEqual(state["tasks"]["publish_note"]["status"], "todo")
        # Android 2.87 hides the "去聊天" button without printing 已完成.
        self.assertEqual(state["tasks"]["chat"]["status"], "done")
        self.assertEqual(state["tasks"]["watch_video"]["status"], "done")

    def test_android_config_template(self):
        text = render_config_template("auto", platform="android", serial="127.0.0.1:5555")
        data = tomllib.loads(text)
        self.assertEqual(data["platform"], "android")
        self.assertEqual(data["device"]["serial"], "127.0.0.1:5555")
        self.assertEqual(data["activity"]["preset"], "qingchun-huliang-android")
        self.assertEqual(data["run"]["daily_tasks"], ["publish_note", "chat"])
        self.assertEqual(data["run"]["manual_tasks"], ["student_auth"])

    def test_android_one_time_tasks_are_automated(self):
        preset = load_preset("qingchun-huliang-android")
        for task_id in ("join_club", "watch_video"):
            task = preset["tasks"][task_id]
            self.assertFalse(task.get("manual", False))
            self.assertTrue(task["steps"])
        self.assertTrue(preset["tasks"]["student_auth"]["manual"])


class AndroidScreenshotTests(unittest.TestCase):
    @staticmethod
    def _button_image(centers):
        image = Image.new("RGB", (758, 1348), "white")
        draw = ImageDraw.Draw(image)
        for cx, cy in centers:
            draw.rounded_rectangle(
                (cx - 49, cy - 20, cx + 49, cy + 20),
                radius=18,
                fill=(42, 42, 42),
            )
        return image

    def test_dark_task_buttons_are_detected_in_order(self):
        centers = [(648, 713), (648, 844), (648, 974), (648, 1111)]
        image = self._button_image(centers)
        detected = AndroidClient._dark_action_buttons(None, image)
        self.assertEqual(detected, centers)

    def test_task_action_maps_target_to_ordered_button(self):
        centers = [(648, 713), (648, 844), (648, 974)]
        image = self._button_image(centers)
        client = object.__new__(AndroidClient)
        client.list_items = lambda: [
            {"label": "去认证", "width": 0, "height": 0},
            {"label": "去发布", "width": 0, "height": 0},
            {"label": "去观看", "width": 0, "height": 0},
        ]
        client._screenshot_image = lambda: image
        captured = {}
        client.tap_points = lambda x, y: captured.update(x=x, y=y)
        client.tap_task_action(["去认证", "去发布", "去观看"], "去观看")
        self.assertEqual(captured, {"x": 648, "y": 974})

    def test_blue_chat_link_is_detected(self):
        image = Image.new("RGB", (758, 1348), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((470, 906, 573, 928), fill=(61, 139, 237))
        detected = AndroidClient._blue_text_bands(None, image)
        self.assertEqual(detected, [(521, 917)])

    def test_clipped_chat_link_falls_back_to_blue_band(self):
        image = Image.new("RGB", (758, 1348), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((470, 906, 573, 928), fill=(61, 139, 237))
        client = object.__new__(AndroidClient)
        client.list_items = lambda: [
            {"label": "欢迎参加活动！点击查看>", "width": 0, "height": 0}
        ]
        client._screenshot_image = lambda: image
        captured = {}
        client.tap_points = lambda x, y: captured.update(x=x, y=y)
        client.tap_chat_activity_link()
        self.assertEqual(captured, {"x": 521, "y": 917})

    def test_hive_header_requires_positive_bounds(self):
        client = object.__new__(AndroidClient)
        zero_bounds = [{"label": "社团", "width": 0, "height": 0, "x": 0, "y": 0}]
        visible = [{"label": "社团", "width": 60, "height": 28, "x": 68, "y": 86}]
        self.assertFalse(client._hive_selected(zero_bounds, "社团"))
        self.assertTrue(client._hive_selected(visible, "社团"))


if __name__ == "__main__":
    unittest.main()
