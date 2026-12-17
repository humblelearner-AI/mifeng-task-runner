import tomllib
import unittest

from mifeng_runner.android import parse_ui_xml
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


if __name__ == "__main__":
    unittest.main()
