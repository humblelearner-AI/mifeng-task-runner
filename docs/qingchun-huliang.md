# 青春护粮活动记录（研究笔记）

活动：青春护粮安 共赴好食光  
activityId：`TaskActivity-94dd095d9981`  
研究日期：2026-12-16  
测试版本：网易小蜜蜂 iOS 2.84.0（995）、iPhone15,4、iOS 27.2.1、中文界面

本文件只记录活动和界面研究结论，不含账号凭证、个人信息、抓包原文或签名密钥。

## 1. 登录结论

**青春护粮没有独立的登录页或独立账号。** 活动接口携带网易小蜜蜂主账号的会话请求头（如 `User-id`、`User-tk`、`User-U`、`User-D`、`User-N`、`User-RC`、`User-ssn`）。本项目的自动化起点是“小蜜蜂已登录，活动页在前台”。

主账号登录、短信验证码和切换小蜜蜂主账号的流程不在 v0.1.0 的范围内。

入口：在小蜜蜂 AI 对话发送“青春护粮安”，点击回复中的活动链接进入。

## 2. 界面任务

| 任务 | 积分 | 分类 | 自动化 | 状态说明 |
|---|---:|---|---|---|
| 加入“光盘节粮行动”社团 | +2 | 每人 1 次 | `join_club` | 会进入社团群聊 |
| 完成学生认证 | +3 | 每人 1 次 | 手动 | 需要学校、学生卡/学生证照片或学信网认证 |
| 在社团发布一篇节粮爱粮笔记 | +3 | 每日 1 次 | `publish_note` | 公开可见，需 `--yes` |
| 观看学习视频笔记 | +5 | 每人 1 次 | `watch_video` | 打开“小光”的视频，等待播放结束 |
| 和龙虾聊聊，记录今日饮食 | +3 | 每日 1 次 | `chat` | 发送到 AI 聊天记录，需 `--yes` |

## 3. 实测流程

- `join_club`：活动页 `去加入` → 社团页 `加入社团` → 群邀请页 `加入群聊` → 用返回/左边缘手势回到活动页。
- `watch_video`：`去观看` → 进入“小光”主页 → 打开《节粮微课堂，看一碗饭的学问多少》→ 等待播放 → 返回活动页。
- `chat`：`去聊天` → 输入框输入一餐描述 → `发送` → 等待 AI 回复记录饮食。聊天关闭后会回到首页，所以 `daily` 把 `chat` 放在最后。
- `publish_note`：`去发布` → `发社团笔记` → `写文字` → `写想法` → 输入正文 → `完成` → `生成` → 预览页 `确定` → 发布页 `发布笔记` → 返回活动页。
- `student_auth`：活动页 `去认证` → 在校生认证 → 填学校 → 上传学生卡/学生证，或走学信网学籍认证 → 提交审核。v0.1.0 留给用户手动完成。

## 4. 观察到的接口（不用于 v0.1.0 的 HTTP 自动化）

统一域名：`https://api.mifengs.com`（App 通过 HTTPDNS 直连 IP，Host 仍为 `api.mifengs.com`）

- 活动首页：`GET /newsapp-activity/worklife/api/v1/task-activity/home?activityId=TaskActivity-94dd095d9981`
- 任务配置：`GET /newsapp-activity/worklife/api/v1/task-activity/taskConfig`
- 信息登记：`POST /newsapp-activity/worklife/api/v1/task-activity/information/report`
- 加入群聊：`POST /worklife-go/api/v1/nc/chat/join-group`
- 视频：`GET /worklife/api/v1/ugc/rec/video/list`，视频资源为 m3u8
- 任务回调：`POST /newsapp-activity/worklife/api/v1/task-activity/doAction`
  - 看视频返回 `taskId=10000, status=1`
  - 发笔记返回 `taskId=11000, status=1`
- 发布笔记：`POST /worklife/api/v2/ugc/add`，配合 `POST /worklife/api/v3/ugc/textToImg`
- 聊天：私聊入口来自活动任务的 `skipUrl`（带 `encPassport`）；发送消息走已有 IM 会话，抓到的是长连接/既有会话，不是单独的一次性 HTTP 请求。

这些 POST 的请求体是加密或编码数据，请求头包含 `X-NR-SIGN`、`X-NR-TS` 等签名信息。v0.1.0 使用 WDA 界面自动化，纯 HTTP 请求脚本留作后续研究。

## 5. 积分与天数

- 加入社团 2 分、看视频 5 分、聊天 3 分、发笔记 3 分：当天共计 13 分。
- 学生认证完成且审核通过后当天再加 3 分，达到 16 分。
- 之后每天可重复：发笔记 3 分 + 聊天 3 分 = 6 分。
- 16 + 4 × 6 = 40 分：含今天共 5 天。
- 不做学生认证：13 分，还差 27 分；27 / 6 → 还需要 5 天，含今天共 6 个自然日。
- 以上按任务页面“每人 1 次 / 每日 1 次”和当前积分显示推算，实际以 App 当天规则为准。
