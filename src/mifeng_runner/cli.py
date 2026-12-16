"""Command line interface for mifeng-task-runner."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .config import load_config, render_config_template
from .planner import build_plan
from .status import parse_activity_status
from .wda import (
    RunnerError,
    WdaClient,
    choose_device,
    list_devices,
    pymobiledevice3_version,
    query_app,
    wda_ready,
)
from .workflow import WorkflowRunner, load_preset


def emit_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2), flush=True)


def _preset(config: dict[str, Any]) -> dict[str, Any]:
    return load_preset(str(config.get("activity", {}).get("preset", "qingchun-huliang")))


def _client_for(config: dict[str, Any]) -> tuple[WdaClient, dict[str, Any]]:
    device = choose_device(config)
    udid = str(device.get("UniqueDeviceID") or device.get("Identifier") or "")
    client = WdaClient(
        udid=udid,
        port=int(config["device"].get("wda_port", 8100)),
        timeout=float(config["device"].get("wda_timeout", 20.0)),
    )
    if not udid:
        raise RunnerError("设备没有返回 UDID")
    return client, device


def _short_device(device: dict[str, Any]) -> dict[str, Any]:
    keep = (
        "DeviceName",
        "ProductType",
        "ProductVersion",
        "ConnectionType",
        "UniqueDeviceID",
        "Identifier",
    )
    return {key: device[key] for key in keep if device.get(key) is not None}


def _pretend_client(config: dict[str, Any]) -> WdaClient:
    return WdaClient(
        udid=None,
        port=int(config["device"].get("wda_port", 8100)),
        timeout=float(config["device"].get("wda_timeout", 20.0)),
    )


def _print_task_table(result: dict[str, Any], *, json_output: bool) -> None:
    if json_output:
        emit_json(result)
        return
    if not result.get("on_activity_page"):
        print(result.get("hint") or "没有识别到活动页。")
        return
    print(f"当前积分: {result.get('score')} / {result.get('goal_points')}")
    print(f"还差: {result.get('remaining')} 分")
    for task_id, task in result.get("tasks", {}).items():
        print(
            f"  {task_id:14} {task.get('status', 'unknown'):8} "
            f"+{task.get('points', 0):<2} {task.get('name', '')}"
        )


def _sum_daily_points(config: dict[str, Any], preset: dict[str, Any]) -> int:
    tasks = preset.get("tasks", {})
    total = 0
    for task_id in config.get("run", {}).get("daily_tasks", []):
        task = tasks.get(task_id)
        if isinstance(task, dict):
            total += int(task.get("points", 0))
    return total or 6


def cmd_doctor(args: argparse.Namespace) -> int:
    config, config_path = load_config(args.config)
    checks: list[dict[str, Any]] = []
    device: dict[str, Any] = {}

    def add_check(name: str, required: bool, ok: bool, detail: str) -> None:
        checks.append({"name": name, "required": required, "ok": bool(ok), "detail": detail})

    py_ok = sys.version_info >= (3, 11)
    add_check("python>=3.11", True, py_ok, sys.version.split()[0])

    try:
        version = pymobiledevice3_version()
        if not version:
            try:
                version = importlib.metadata.version("pymobiledevice3")
            except importlib.metadata.PackageNotFoundError:
                version = ""
        add_check("pymobiledevice3", True, bool(version), version or "未安装")
    except RunnerError as exc:
        add_check("pymobiledevice3", True, False, str(exc))

    try:
        device = choose_device(config)
        add_check("iphone-connected", True, True, _short_device(device))
    except RunnerError as exc:
        add_check("iphone-connected", True, False, str(exc))

    client: WdaClient | None = None
    if device:
        try:
            client = WdaClient(
                udid=str(device.get("UniqueDeviceID") or device.get("Identifier") or ""),
                port=int(config["device"].get("wda_port", 8100)),
                timeout=float(config["device"].get("wda_timeout", 20.0)),
            )
            status = client.status()
            ready = wda_ready(status)
            build = (
                (status.get("value") or {}).get("build")
                if isinstance(status.get("value"), dict)
                else None
            )
            add_check("wda", True, ready, build or status.get("value"))
        except RunnerError as exc:
            add_check("wda", True, False, str(exc))

    try:
        udid = str(device.get("UniqueDeviceID") or device.get("Identifier") or "")
        if udid:
            app = query_app(udid, str(config["device"].get("bundle_id", "com.netease.community")))
            if app:
                add_check(
                    "app",
                    True,
                    True,
                    {
                        "bundle_id": config["device"].get("bundle_id", "com.netease.community"),
                        "version": app.get("CFBundleShortVersionString"),
                        "build": app.get("CFBundleVersion"),
                        "display_name": app.get("CFBundleDisplayName"),
                    },
                )
            else:
                add_check("app", True, False, "没有查询到配置的 App")
        else:
            add_check("app", True, False, "没有设备 UDID")
    except RunnerError as exc:
        add_check("app", True, False, str(exc))

    if client is not None:
        try:
            preset = _preset(config)
            items = client.list_items()
            state = parse_activity_status(items, preset)
            add_check(
                "activity-page",
                False,
                bool(state.get("on_activity_page")),
                "活动页已在前台"
                if state.get("on_activity_page")
                else "请先在手机上打开 青春护粮 活动页；这是可选的界面检查",
            )
        except RunnerError as exc:
            add_check("activity-page", False, False, str(exc))

    required_ok = all(check["ok"] for check in checks if check["required"])
    payload = {
        "ok": required_ok,
        "version": __version__,
        "config": str(config_path),
        "checks": checks,
        "device": _short_device(device) if device else None,
        "note": "doctor 中的 activity-page 为可选检查；把手机停在活动页后再运行 status。",
    }
    if args.json:
        emit_json(payload)
    else:
        print(f"mifeng-runner {__version__}  配置: {config_path}")
        for check in checks:
            flag = "OK" if check["ok"] else ("WARN" if not check["required"] else "FAIL")
            print(f"[{flag}] {check['name']}: {check['detail']}")
        print(f"结果: {'通过' if required_ok else '有必需项未通过'}")
    return 0 if required_ok else 2


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.config).expanduser() if args.config else Path.cwd() / "config.toml"
    if path.exists() and not args.force:
        raise RunnerError(f"配置文件已存在: {path}；要覆盖请加 --force")

    udid = args.udid or ""
    detected_note = ""
    if not udid:
        try:
            devices = list_devices()
            usb_iphones = [
                d
                for d in devices
                if d.get("ConnectionType") == "USB" and d.get("DeviceClass") == "iPhone"
            ]
            choice = usb_iphones[0] if usb_iphones else (devices[0] if devices else None)
            if choice:
                udid = str(choice.get("UniqueDeviceID") or choice.get("Identifier") or "")
                detected_note = "自动检测"
        except RunnerError:
            udid = ""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_config_template(udid or "auto"), encoding="utf-8")
    message = {
        "ok": True,
        "config": str(path),
        "udid": udid or "auto",
        "detected": detected_note,
        "next": "打开手机上的 青春护粮 活动页，运行 `mifeng-runner doctor --json` 或 `mifeng-runner status --json`。",
    }
    if args.json:
        emit_json(message)
    else:
        print(f"已写入配置: {path}")
        print(f"UDID: {message['udid']} ({detected_note or '手动/占位'})")
        print(message["next"])
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    config, config_path = load_config(args.config)
    preset = _preset(config)
    client, device = _client_for(config)
    items = client.list_items()
    result = parse_activity_status(items, preset)
    result["device"] = _short_device(device)
    result["config"] = str(config_path)
    _print_task_table(result, json_output=args.json)
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    config, _ = load_config(args.config)
    preset = _preset(config)
    daily = set(config.get("run", {}).get("daily_tasks", []))
    payload = {
        "preset": preset.get("meta", {}).get("name"),
        "title": preset.get("meta", {}).get("title"),
        "tasks": [],
    }
    for task_id, task in preset.get("tasks", {}).items():
        payload["tasks"].append(
            {
                "id": task_id,
                "name": task.get("name", ""),
                "points": int(task.get("points", 0)),
                "kind": task.get("kind", ""),
                "action_text": task.get("action_text", ""),
                "manual": bool(task.get("manual", False)),
                "confirm": bool(task.get("confirm", False)),
                "daily": task_id in daily,
                "summary": task.get("summary", ""),
            }
        )
    if args.json:
        emit_json(payload)
    else:
        print(f"{payload['title']}  ({payload['preset']})")
        for task in payload["tasks"]:
            flags = []
            if task["daily"]:
                flags.append("daily")
            if task["manual"]:
                flags.append("manual")
            if task["confirm"]:
                flags.append("confirm")
            print(
                f"  {task['id']:14} +{task['points']:<2} [{','.join(flags) or 'normal'}] "
                f"{task['name']}"
            )
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    config, _ = load_config(args.config)
    preset = _preset(config)
    task = preset.get("tasks", {}).get(args.task)
    if not isinstance(task, dict):
        raise RunnerError(
            f"未知任务: {args.task}。可用: {', '.join(preset.get('tasks', {}).keys())}"
        )

    json_output = bool(args.json)
    log = (lambda text: print(text, file=sys.stderr, flush=True)) if json_output else print
    if args.dry_run or task.get("manual"):
        client = _pretend_client(config)
    else:
        client, _ = _client_for(config)
    runner = WorkflowRunner(client, config, preset, log=log)
    result = runner.run_task(args.task, yes=args.yes, dry_run=args.dry_run)

    if json_output:
        emit_json(result)
    else:
        status = result.get("status")
        if status == "manual":
            print(f"{result.get('name')} 需要手动完成：")
            for line in result.get("instructions", []):
                print(f"  - {line}")
        elif status == "dry-run":
            print(f"dry-run: {result.get('name')}")
            for index, step in enumerate(result.get("steps", []), start=1):
                print(f"  {index}. {step}")
            if result.get("confirm"):
                print("  注意：正式执行时需要加 --yes 确认。")
        elif status == "skipped":
            print(f"跳过: {result.get('name')} - {result.get('reason')}")
        else:
            print(f"任务: {result.get('name')} ({result.get('status')})")
            if "score" in result:
                print(f"积分: {result.get('score')} / 剩余 {result.get('remaining')}")
    return 0


def _run_daily(args: argparse.Namespace) -> int:
    config, _ = load_config(args.config)
    preset = _preset(config)
    task_ids = list(config.get("run", {}).get("daily_tasks", []))
    json_output = bool(args.json)
    log = (lambda text: print(text, file=sys.stderr, flush=True)) if json_output else print
    if not args.dry_run:
        client, _ = _client_for(config)
    else:
        client = _pretend_client(config)
    runner = WorkflowRunner(client, config, preset, log=log)
    results: list[dict[str, Any]] = []
    for task_id in task_ids:
        results.append(runner.run_task(task_id, yes=args.yes, dry_run=args.dry_run))
    payload = {"mode": "daily", "tasks": task_ids, "results": results}
    if json_output:
        emit_json(payload)
    else:
        for result in results:
            status = result.get("status")
            if status == "dry-run":
                print(f"dry-run: {result.get('name')} ({len(result.get('steps', []))} steps)")
            elif status == "skipped":
                print(f"跳过: {result.get('name')} - {result.get('reason')}")
            else:
                print(f"{result.get('name')}: {status}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    config, _ = load_config(args.config)
    preset = _preset(config)
    if args.score is None:
        client, _ = _client_for(config)
        state = parse_activity_status(client.list_items(), preset)
        if not state.get("on_activity_page") or state.get("score") is None:
            raise RunnerError("从当前界面读不到积分；请先打开活动页，或直接传 --score")
        score = int(state["score"])
    else:
        score = int(args.score)

    daily_points = (
        args.daily_points
        if args.daily_points is not None
        else _sum_daily_points(config, preset)
    )
    goal = args.goal if args.goal is not None else int(preset.get("meta", {}).get("goal_points", 40))
    auth_points = int(preset.get("tasks", {}).get("student_auth", {}).get("points", 3))
    plan = build_plan(
        score,
        goal_points=goal,
        daily_points=daily_points,
        student_auth=args.auth,
        student_auth_points=auth_points,
    )
    if args.json:
        emit_json(plan)
    else:
        print(
            f"当前 {plan['current_score']} 分；今天结束后预计 {plan['today_projected_score']} 分；"
            f"目标 {plan['goal_points']} 分。"
        )
        for day in plan["schedule"]:
            print(
                f"  第 {day['day']} 天 {day['date']} "
                f"+{day['points_added']} → {day['projected_score']}"
            )
        print(f"共 {plan['days_including_today']} 天（含今天）。")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mifeng-runner",
        description="网易小蜜蜂任务活动的 iOS WDA 界面自动化工具（示例：青春护粮）。",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_config(p: argparse.ArgumentParser) -> None:
        p.add_argument("--config", "-c", help="config.toml 的路径，默认当前目录")

    p = sub.add_parser("doctor", help="检查 Python / 设备 / WDA / App 环境")
    add_config(p)
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("init", help="自动检测设备并生成 config.toml")
    add_config(p)
    p.add_argument("--udid", help="手动指定设备 UDID；默认自动检测")
    p.add_argument("--force", action="store_true", help="覆盖已有配置")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("status", help="读取当前活动页的积分与任务状态")
    add_config(p)
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("list", help="列出当前 preset 的任务")
    add_config(p)
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("run", help="执行一个任务")
    add_config(p)
    p.add_argument("task", help="preset 里的任务 id，例如 publish_note / chat")
    p.add_argument("--yes", action="store_true", help="确认会公开发布内容或加入群聊")
    p.add_argument("--dry-run", action="store_true", help="只打印步骤，不接触手机")
    p.add_argument("--json", action="store_true", help="输出 JSON，日志写到 stderr")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("daily", help="按配置顺序执行每日任务")
    add_config(p)
    p.add_argument("--yes", action="store_true", help="确认会公开发布内容或发送聊天消息")
    p.add_argument("--dry-run", action="store_true", help="只打印步骤，不接触手机")
    p.add_argument("--json", action="store_true", help="输出 JSON，日志写到 stderr")
    p.set_defaults(func=_run_daily)

    p = sub.add_parser("plan", help="按当前积分估算达到目标所需天数")
    add_config(p)
    p.add_argument("--score", type=int, help="当前积分；省略时读取手机活动页")
    p.add_argument("--auth", choices=["pending", "done", "skip"], default="pending",
                   help="学生认证是否计入今天的积分")
    p.add_argument("--daily-points", type=int, help="每天可获得的积分，默认从 preset 计算")
    p.add_argument("--goal", type=int, help="目标积分，默认取 preset 的 goal_points")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_plan)

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except RunnerError as exc:
        if getattr(args, "json", False):
            emit_json({"ok": False, "error": str(exc)})
        else:
            print(f"错误: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\n已中断", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
