"""Thin wrappers around pymobiledevice3's usbmux and WebDriverAgent commands."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any, Sequence

from .errors import RunnerError


def _pymobiledevice3_prefix() -> list[str]:
    return [sys.executable, "-X", "utf8", "-m", "pymobiledevice3"]


def _run(args: Sequence[str], timeout: float = 120.0) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        return subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
    except FileNotFoundError as exc:
        raise RunnerError(f"探针程序启动失败: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RunnerError(f"命令超时: {' '.join(list(args)[:7])} ...") from exc


def _checked(args: Sequence[str], timeout: float = 120.0) -> subprocess.CompletedProcess[str]:
    proc = _run(args, timeout=timeout)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()
        if len(tail) > 800:
            tail = tail[-800:]
        raise RunnerError(f"pymobiledevice3 返回 {proc.returncode}: {tail}")
    return proc


def parse_json_output(text: str) -> Any:
    """Find and decode the first JSON value in command output."""
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char not in "[{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        return value
    raise RunnerError("命令输出中没有可解析的 JSON")


def pymobiledevice3_version() -> str:
    proc = _run(_pymobiledevice3_prefix() + ["version"], timeout=30.0)
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def list_devices() -> list[dict[str, Any]]:
    proc = _checked(_pymobiledevice3_prefix() + ["usbmux", "list"], timeout=60.0)
    data = parse_json_output(proc.stdout)
    if not isinstance(data, list):
        raise RunnerError("usbmux list 返回的不是设备数组")
    return data


def choose_device(config: dict[str, Any]) -> dict[str, Any]:
    """Resolve the configured UDID, preferring a USB-connected iPhone."""
    wanted = str(config.get("device", {}).get("udid") or "auto").strip()
    devices = list_devices()
    if not devices:
        raise RunnerError("没有发现已连接的 iOS 设备，请检查 USB、解锁与信任弹窗")

    if wanted and wanted.lower() != "auto":
        for device in devices:
            if wanted in {
                device.get("UniqueDeviceID"),
                device.get("Identifier"),
                device.get("SerialNumber"),
            }:
                return device
        raise RunnerError(f"没有找到配置中的设备: {wanted}")

    for device in devices:
        if device.get("ConnectionType") == "USB" and device.get("DeviceClass") == "iPhone":
            return device
    for device in devices:
        if device.get("ConnectionType") == "USB":
            return device
    return devices[0]


def query_app(udid: str, bundle_id: str) -> dict[str, Any] | None:
    args = _pymobiledevice3_prefix() + [
        "apps",
        "query",
        "--udid",
        udid,
        "--no-calculate-sizes",
        bundle_id,
    ]
    proc = _run(args, timeout=120.0)
    if proc.returncode != 0:
        return None
    try:
        data = parse_json_output(proc.stdout)
    except RunnerError:
        return None
    if not isinstance(data, dict):
        return None
    app = data.get(bundle_id)
    return app if isinstance(app, dict) else None


class WdaClient:
    """Minimal WebDriverAgent client backed by pymobiledevice3 CLI commands."""

    def __init__(
        self,
        *,
        udid: str | None = None,
        port: int = 8100,
        timeout: float = 20.0,
    ) -> None:
        self.udid = udid if udid and udid.lower() != "auto" else None
        self.port = int(port)
        self.timeout = float(timeout)

    def _command(self, args: Sequence[str]) -> list[str]:
        cmd = _pymobiledevice3_prefix() + ["developer", "wda", *args]
        cmd += ["--port", str(self.port), "--timeout", str(self.timeout)]
        if self.udid:
            cmd += ["--udid", self.udid]
        return cmd

    @property
    def _command_timeout(self) -> float:
        return max(60.0, self.timeout * 3)

    def status(self) -> dict[str, Any]:
        proc = _checked(self._command(["status"]), timeout=self._command_timeout)
        data = parse_json_output(proc.stdout)
        if not isinstance(data, dict):
            raise RunnerError("WDA status 返回格式异常")
        return data

    def list_items(self) -> list[dict[str, Any]]:
        proc = _checked(
            self._command(["list-items", "--with-rect"]),
            timeout=self._command_timeout,
        )
        data = parse_json_output(proc.stdout)
        if not isinstance(data, list):
            raise RunnerError("WDA list-items 返回的不是元素数组")
        return data

    def tap(
        self,
        selector: str,
        *,
        using: str = "name",
        x_ratio: float = 0.5,
        y_ratio: float = 0.5,
    ) -> str:
        # x_ratio/y_ratio are accepted for the shared Android workflow API;
        # pymobiledevice3 WDA tap targets the centre of the element itself.
        del x_ratio, y_ratio
        proc = _checked(
            self._command(["tap", selector, "--using", using]),
            timeout=self._command_timeout,
        )
        return proc.stdout.strip()

    def type_text(self, text: str) -> str:
        proc = _checked(self._command(["type", text]), timeout=self._command_timeout)
        return proc.stdout.strip()

    def swipe(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        *,
        duration: float = 0.35,
    ) -> str:
        proc = _checked(
            self._command(
                [
                    "swipe",
                    str(int(start_x)),
                    str(int(start_y)),
                    str(int(end_x)),
                    str(int(end_y)),
                    "--duration",
                    str(duration),
                ]
            ),
            timeout=self._command_timeout,
        )
        return proc.stdout.strip()


def wda_ready(status: dict[str, Any]) -> bool:
    """Interpret both old and new pymobiledevice3 WDA status responses."""
    value = status.get("value")
    if isinstance(value, dict):
        if value.get("ready") is True:
            return True
        if value.get("state") == "success":
            return True
        if value.get("message") and not value.get("error"):
            # Some WDA versions omit `ready` but still report readiness here.
            return "ready" in str(value.get("message")).lower()
    return bool(status.get("sessionId")) and not status.get("error")
