"""ADB / Android UI automation client for 应用宝 (Androws) and Android emulators.

The Windows build of 网易小蜜蜂 runs in Tencent Androws (Android 13) on a virtual
display.  This module reads the UI with ``uiautomator dump`` and drives it with
``adb shell input``.  Unicode text is inserted through the Android system
clipboard using a tiny shell-side DEX helper; the clipboard content is then
pasted with KEYCODE_PASTE.
"""

from __future__ import annotations

import base64
import importlib.resources
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable, Sequence

from .errors import RunnerError


# ---------------------------------------------------------------------------
# ADB discovery helpers (also used by init/doctor)
# ---------------------------------------------------------------------------


def resolve_adb_path(configured: str | None = None) -> str:
    if configured and str(configured).lower() != "adb":
        path = Path(str(configured)).expanduser()
        if not path.exists():
            raise RunnerError(f"找不到配置中的 adb: {path}")
        return str(path)

    found = shutil.which("adb")
    if found:
        return found

    # A Windows install from scrcpy/winget is common.  Also check Android SDK.
    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        packages = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if packages.exists():
            candidates.extend(packages.glob("Genymobile.scrcpy*/**/adb.exe"))
    for env in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        value = os.environ.get(env)
        if value:
            candidates.append(Path(value) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb"))
    candidates.append(Path(r"C:\Android\Sdk\platform-tools\adb.exe"))
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise RunnerError("没有找到 adb；请先安装 scrcpy 或 Android platform-tools，并把 adb 放进 PATH。")


def _run_process(
    args: Sequence[str],
    *,
    timeout: float = 60.0,
    binary: bool = False,
) -> subprocess.CompletedProcess[Any]:
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        return subprocess.run(
            list(args),
            capture_output=True,
            text=not binary,
            encoding=None if binary else "utf-8",
            errors=None if binary else "replace",
            timeout=timeout,
            env=env,
        )
    except FileNotFoundError as exc:
        raise RunnerError(f"程序启动失败: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RunnerError(f"命令超时: {' '.join(str(x) for x in args[:7])} ...") from exc


def adb_version(adb: str) -> str:
    proc = _run_process([adb, "version"], timeout=20.0)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        raise RunnerError(f"adb version 失败: {tail}")
    first = (proc.stdout or "").splitlines()
    return first[0].strip() if first else "adb"


def list_adb_devices(adb: str) -> list[dict[str, str]]:
    proc = _run_process([adb, "devices"], timeout=30.0)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        raise RunnerError(f"adb devices 失败: {tail}")
    devices: list[dict[str, str]] = []
    for line in (proc.stdout or "").splitlines()[1:]:
        line = line.strip()
        if not line or "\t" not in line:
            continue
        serial, state = line.split("\t", 1)
        devices.append({"serial": serial.strip(), "state": state.strip()})
    return devices


def _run_adb(
    adb: str,
    serial: str | None,
    args: Sequence[str],
    *,
    timeout: float = 60.0,
    binary: bool = False,
) -> subprocess.CompletedProcess[Any]:
    command = [adb]
    if serial:
        command += ["-s", serial]
    command += list(args)
    return _run_process(command, timeout=timeout, binary=binary)


def _adb_shell(
    adb: str,
    serial: str,
    command: str,
    *,
    timeout: float = 60.0,
) -> str:
    proc = _run_adb(adb, serial, ["shell", command], timeout=timeout)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-800:]
        raise RunnerError(f"adb shell 返回 {proc.returncode}: {tail}")
    return proc.stdout or ""


def choose_adb_serial(
    adb: str,
    package: str,
    wanted: str | None = None,
    *,
    timeout: float = 30.0,
) -> str:
    devices = [item for item in list_adb_devices(adb) if item.get("state") == "device"]
    if not devices:
        raise RunnerError("没有发现可用的 ADB 设备；请先启动应用宝并打开网易小蜜蜂。")

    wanted = (wanted or "auto").strip()
    serials = [item["serial"] for item in devices]
    if wanted.lower() != "auto":
        if wanted in serials:
            return wanted
        raise RunnerError(f"没有找到 ADB 设备: {wanted}；当前: {', '.join(serials)}")
    if len(serials) == 1:
        return serials[0]

    # ABox exposes the same device as 127.0.0.1:5555 and emulator-5554.
    # Prefer a serial that actually has 网易小蜜蜂 installed.
    with_package: list[str] = []
    for serial in serials:
        proc = _run_adb(adb, serial, ["shell", f"pm path {package}"], timeout=timeout)
        if proc.returncode == 0 and "package:" in (proc.stdout or ""):
            with_package.append(serial)
    candidates = with_package or serials
    for preferred in ("127.0.0.1:5555", "emulator-5554"):
        if preferred in candidates:
            return preferred
    return candidates[0]


# ---------------------------------------------------------------------------
# UI tree parsing helpers
# ---------------------------------------------------------------------------


_BOUNDS_RE = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


def parse_bounds(value: str | None) -> tuple[int, int, int, int]:
    if not value:
        return 0, 0, 0, 0
    match = _BOUNDS_RE.search(value)
    if not match:
        return 0, 0, 0, 0
    x1, y1, x2, y2 = (int(group) for group in match.groups())
    return x1, y1, x2, y2


def parse_ui_xml(xml_text: str) -> tuple[list[dict[str, Any]], str]:
    """Convert an Android uiautomator hierarchy into normalized client items."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise RunnerError(f"uiautomator XML 解析失败: {exc}") from exc

    items: list[dict[str, Any]] = []
    root_package = ""
    for node in root.iter("node"):
        package = node.get("package") or ""
        if package and not root_package:
            root_package = package
        text = node.get("text") or ""
        desc = node.get("content-desc") or ""
        resource_id = node.get("resource-id") or ""
        class_name = node.get("class") or ""
        x1, y1, x2, y2 = parse_bounds(node.get("bounds"))
        width = max(0, x2 - x1)
        height = max(0, y2 - y1)
        label = text if text else desc
        name = desc if desc and desc != label else ""
        item: dict[str, Any] = {
            "text": text,
            "content_desc": desc,
            "label": label,
            "name": name,
            "value": "",
            "resource_id": resource_id,
            "class": class_name,
            "package": package,
            "bounds": (x1, y1, x2, y2),
            "x": x1,
            "y": y1,
            "x2": x2,
            "y2": y2,
            "width": width,
            "height": height,
            "clickable": node.get("clickable") == "true",
            "enabled": node.get("enabled") != "false",
            "focused": node.get("focused") == "true",
            "scrollable": node.get("scrollable") == "true",
            # The Android RN page exposes all of its text through the
            # hierarchy dump.  Keep off-screen nodes visible to status parsing;
            # geometry is checked separately before tapping.
            "visible": "true",
            "on_screen": width > 0 and height > 0,
        }
        item["center_x"] = x1 + width / 2
        item["center_y"] = y1 + height / 2
        items.append(item)
    return items, root_package


def _contains_text(item: dict[str, Any], needle: str) -> bool:
    if not needle:
        return False
    for key in ("text", "content_desc", "label", "name"):
        value = item.get(key)
        if isinstance(value, str) and needle in value:
            return True
    return False


def _matches(item: dict[str, Any], selector: str, using: str) -> bool:
    selector = str(selector).strip()
    mode = str(using or "name").strip().lower()
    if mode in {"name", "label", "text"}:
        return any(
            isinstance(item.get(key), str) and item.get(key, "").strip() == selector
            for key in ("text", "content_desc", "label", "name")
        )
    if mode == "contains":
        return _contains_text(item, selector)
    if mode == "id":
        resource_id = str(item.get("resource_id") or "")
        return resource_id == selector or resource_id.endswith("/" + selector)
    if mode == "class":
        return str(item.get("class") or "") == selector
    if mode == "xpath":
        raise RunnerError("Android 端暂不支持 xpath selector；请修改 Android preset 使用 name/id。")
    raise RunnerError(f"未知 selector 类型: {using}")


class AndroidClient:
    """Small Android UI automation client for one display/package."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        dev = config.get("device", {})
        self.adb = resolve_adb_path(str(dev.get("adb_path") or "adb"))
        self.package = str(dev.get("package") or dev.get("bundle_id") or "com.netease.community")
        self.serial = choose_adb_serial(
            self.adb,
            self.package,
            str(dev.get("serial") or "auto"),
        )
        self.timeout = float(dev.get("adb_timeout", 60.0))
        self.display_id_override = str(dev.get("display_id") or "auto").strip()
        self.auto_focus = bool(dev.get("auto_focus", True))
        self.androws_from = str(dev.get("androws_from") or "2")
        self.androws_launcher = self._resolve_launcher(dev)
        self._device_profile = self._read_device_profile()
        self._display_id: int | None = None
        self._screen_cache: dict[int, tuple[int, int]] = {}
        self._helper_pushed = False
        self._helper_dex: bytes | None = None
        self._helper_custom = str(dev.get("helper_dex") or "auto")

    # -- device basics -----------------------------------------------------

    def _resolve_launcher(self, dev: dict[str, Any]) -> str | None:
        configured = str(dev.get("androws_launcher") or "auto").strip()
        if configured and configured.lower() != "auto":
            path = Path(configured).expanduser()
            return str(path) if path.exists() else None
        if os.name != "nt":
            return None
        candidates = [
            Path(r"D:\Program Files\Tencent\Androws\Application\AndrowsLauncher.exe"),
            Path(r"C:\Program Files\Tencent\Androws\Application\AndrowsLauncher.exe"),
            Path(r"C:\Program Files (x86)\Tencent\Androws\Application\AndrowsLauncher.exe"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return None

    def _read_device_profile(self) -> dict[str, str]:
        model = self._self_adb_shell("getprop ro.product.model").strip()
        release = self._self_adb_shell("getprop ro.build.version.release").strip()
        sdk = self._self_adb_shell("getprop ro.build.version.sdk").strip()
        return {"model": model, "android_release": release, "android_sdk": sdk}

    def _self_adb_shell(self, command: str, *, timeout: float = 30.0) -> str:
        return _adb_shell(self.adb, self.serial, command, timeout=timeout)

    def _self_adb(self, args: Sequence[str], *, timeout: float | None = None, binary: bool = False):
        return _run_adb(
            self.adb,
            self.serial,
            args,
            timeout=timeout or self.timeout,
            binary=binary,
        )

    def app_info(self) -> dict[str, Any]:
        proc = self._self_adb(["shell", f"pm path {self.package}"], timeout=30.0)
        installed_paths = [
            line.split("package:", 1)[1].strip()
            for line in (proc.stdout or "").splitlines()
            if "package:" in line
        ]
        info: dict[str, Any] = {
            "package": self.package,
            "installed": bool(installed_paths),
            "paths": installed_paths,
            "version": None,
        }
        if not installed_paths:
            return info
        dump = self._self_adb_shell(f"dumpsys package {self.package}")
        match = re.search(r"versionName=([^\s]+)", dump or "")
        if match:
            info["version"] = match.group(1)
        return info

    def display_size(self, display_id: int | None = None) -> tuple[int, int]:
        display = self.display_id if display_id is None else int(display_id)
        if display in self._screen_cache:
            return self._screen_cache[display]
        dump = self._self_adb_shell("dumpsys display")
        pattern = re.compile(
            r"mBaseDisplayInfo=DisplayInfo\{[^\n]*?displayId\s+"
            + str(display)
            + r'"[^\n]*?real\s+(\d+) x (\d+)'
        )
        match = pattern.search(dump or "")
        if not match:
            # Some Android versions name the line differently.
            pattern = re.compile(
                r"displayId\s+" + str(display) + r'"[^\n]*?real\s+(\d+) x (\d+)'
            )
            match = pattern.search(dump or "")
        if match:
            size = (int(match.group(1)), int(match.group(2)))
            self._screen_cache[display] = size
            return size
        dev = self.config.get("device", {})
        width = int(dev.get("screen_width", 0) or 0)
        height = int(dev.get("screen_height", 0) or 0)
        if width > 0 and height > 0:
            self._screen_cache[display] = (width, height)
            return width, height
        raise RunnerError("从 dumpsys display 读不到虚拟显示尺寸；请在 device 配置 screen_width/screen_height。")

    def resolve_display_id(self) -> int:
        if self.display_id_override.lower() != "auto":
            try:
                self._display_id = int(self.display_id_override)
                return self._display_id
            except ValueError as exc:
                raise RunnerError(f"无效的 display_id: {self.display_id_override}") from exc

        dump = self._self_adb_shell("dumpsys window windows")
        lines = (dump or "").splitlines()
        blocks: list[str] = []
        current: list[str] = []
        started = False
        for line in lines:
            if re.match(r"\s*Window #\d+ Window\{", line):
                if started and current:
                    blocks.append("\n".join(current))
                current = [line]
                started = True
            elif started:
                current.append(line)
        if started and current:
            blocks.append("\n".join(current))

        candidates: list[tuple[bool, int]] = []
        for block in blocks:
            if f"package={self.package}" not in block:
                continue
            display_match = re.search(r"mDisplayId=(\d+)", block)
            if not display_match:
                continue
            visibility = re.search(r"mViewVisibility=(0x[0-9a-fA-F]+|\d+)", block)
            surface = re.search(r"mHasSurface=(true|false)", block)
            visible = False
            if visibility:
                try:
                    visible = int(visibility.group(1), 0) == 0
                except ValueError:
                    visible = False
            if visibility is None:
                visible = True
            has_surface = bool(surface and surface.group(1) == "true")
            candidates.append((visible and has_surface, int(display_match.group(1))))

        if not candidates:
            raise RunnerError(
                "没有发现网易小蜜蜂的应用窗口。请先在应用宝中打开网易小蜜蜂，"
                "并让它停留在当前虚拟显示上。"
            )
        visible_candidates = [display for visible, display in candidates if visible]
        if visible_candidates:
            self._display_id = max(visible_candidates)
            return self._display_id
        self._display_id = candidates[0][1]
        return self._display_id

    @property
    def display_id(self) -> int:
        if self._display_id is None:
            return self.resolve_display_id()
        return self._display_id

    def device_summary(self) -> dict[str, Any]:
        return {
            "serial": self.serial,
            "package": self.package,
            "display_id": self.display_id,
            "screen": list(self.display_size()),
            **self._device_profile,
        }

    # -- app focus ---------------------------------------------------------

    def focus_app(self) -> bool:
        if not self.androws_launcher or os.name != "nt":
            return False
        args = [
            self.androws_launcher,
            "--from",
            self.androws_from,
            "--launch-pkg-name",
            self.package,
            "--launch-proc-name",
            "Androws.exe",
        ]
        try:
            subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
        except OSError:
            return False
        time.sleep(2.0)
        return True

    # -- UI dump -----------------------------------------------------------

    def _ui_dump(self) -> tuple[list[dict[str, Any]], str]:
        display = self.display_id
        remote = f"/sdcard/mifeng_runner_ui_{os.getpid()}.xml"
        command = f"uiautomator dump --compressed --display {display} {remote}"
        proc = self._self_adb(["shell", command], timeout=self.timeout)
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        if proc.returncode != 0 or "ERROR" in output.upper() or "null root" in output.lower():
            raise RunnerError(f"uiautomator dump 失败: {output[-500:] or '无输出'}")
        data_proc = self._self_adb(["exec-out", f"cat {remote}"], timeout=self.timeout, binary=True)
        if data_proc.returncode != 0:
            # Older adb implementations may not support exec-out.
            with tempfile.TemporaryDirectory() as tmp:
                local = Path(tmp) / "ui.xml"
                pull = self._self_adb(["pull", remote, str(local)], timeout=self.timeout)
                if pull.returncode != 0 or not local.exists():
                    tail = ((pull.stderr or pull.stdout or "") or "").strip()[-500:]
                    raise RunnerError(f"读取 UI XML 失败: {tail}")
                xml_text = local.read_text(encoding="utf-8", errors="replace")
        else:
            raw = data_proc.stdout
            xml_text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
        self._self_adb(["shell", f"rm -f {remote}"], timeout=15.0)
        items, root_package = parse_ui_xml(xml_text)
        return items, root_package

    def list_items(self) -> list[dict[str, Any]]:
        items, root_package = self._ui_dump()
        app_present = any(item.get("package") == self.package for item in items)
        if not app_present or (root_package and root_package != self.package):
            if self.auto_focus:
                try:
                    if self.focus_app():
                        time.sleep(0.8)
                        items, root_package = self._ui_dump()
                        app_present = any(item.get("package") == self.package for item in items)
                except RunnerError:
                    pass
            if not app_present:
                raise RunnerError(
                    "当前虚拟显示前台的不是网易小蜜蜂；请先把应用宝里的网易小蜜蜂切到前台。"
                )
        return items

    # -- geometry / tapping ------------------------------------------------

    def _visible_matches(self, items: Iterable[dict[str, Any]], selector: str, using: str) -> list[dict[str, Any]]:
        found = [item for item in items if _matches(item, selector, using)]
        visible = [
            item
            for item in found
            if int(item.get("width", 0)) > 0 and int(item.get("height", 0)) > 0
        ]
        if not visible:
            return found
        width, height = self.display_size()
        on_screen = [
            item
            for item in visible
            if 0 <= item.get("center_x", 0) <= width and 0 <= item.get("center_y", 0) <= height
        ]
        return on_screen or visible

    def tap(
        self,
        selector: str,
        *,
        using: str = "name",
        x_ratio: float = 0.5,
        y_ratio: float = 0.5,
    ) -> str:
        items = self.list_items()
        matches = self._visible_matches(items, selector, using)
        if not matches:
            raise RunnerError(f"Android 端没有找到控件: [{using}] {selector}")
        usable = [
            item
            for item in matches
            if int(item.get("width", 0)) > 0 and int(item.get("height", 0)) > 0
        ]
        if not usable:
            raise RunnerError(
                f"控件 [{using}] {selector} 在可访问区域外，没有可点击坐标；"
                "请先滚动到上半屏，或使用 tap_xy。"
            )
        usable.sort(key=lambda item: int(item.get("width", 0)) * int(item.get("height", 0)), reverse=True)
        item = usable[0]
        x = int(item["x"] + item["width"] * float(x_ratio))
        y = int(item["y"] + item["height"] * float(y_ratio))
        return self.tap_points(x, y)

    def tap_points(self, x: int, y: int) -> str:
        display = self.display_id
        self._self_adb(
            ["shell", f"input -d {display} tap {int(x)} {int(y)}"],
            timeout=30.0,
        )
        return f"tap {int(x)},{int(y)}"

    def tap_xy(self, x_ratio: float, y_ratio: float) -> str:
        width, height = self.display_size()
        x = int(round(width * float(x_ratio)))
        y = int(round(height * float(y_ratio)))
        return self.tap_points(x, y)

    def _screenshot_image(self):
        """Return a PIL RGB image of the virtual display."""
        try:
            from PIL import Image
        except ImportError as exc:
            raise RunnerError(
                "Android 任务按钮定位需要 Pillow；请运行 python -m pip install pillow。"
            ) from exc
        remote = f"/sdcard/mifeng_runner_screen_{os.getpid()}.png"
        self._self_adb(
            ["shell", f"screencap -d {self.display_id} -p {remote}"],
            timeout=30.0,
        )
        proc = self._self_adb(
            ["exec-out", f"cat {remote}"],
            timeout=30.0,
            binary=True,
        )
        if proc.returncode != 0 or not isinstance(proc.stdout, (bytes, bytearray)):
            with tempfile.TemporaryDirectory() as tmp:
                local = Path(tmp) / "screen.png"
                pull = self._self_adb(["pull", remote, str(local)], timeout=30.0)
                if pull.returncode != 0 or not local.exists():
                    raise RunnerError("读取 Android 截图失败")
                data = local.read_bytes()
        else:
            data = bytes(proc.stdout)
        self._self_adb(["shell", f"rm -f {remote}"], timeout=15.0)
        return Image.open(io.BytesIO(data)).convert("RGB")

    def _dark_action_buttons(self, image) -> list[tuple[int, int]]:
        """Find dark pill-shaped task action buttons in the right column.

        Android 2.87's accessibility bridge reports zero bounds for the lower
        half of the activity page.  The action buttons have a distinctive dark
        fill and are the only large dark blobs in the right-hand column.
        """
        width, height = image.size
        pixels = image.load()
        x_min = int(width * 0.76)
        x_max = int(width * 0.95)
        y_min = int(height * 0.03)
        y_max = int(height * 0.95)
        seen: set[tuple[int, int]] = set()
        centers: list[tuple[int, int]] = []
        min_area = max(900, int(width * height * 0.001))

        for y in range(y_min, y_max):
            for x in range(x_min, x_max):
                if (x, y) in seen:
                    continue
                r, g, b = pixels[x, y]
                if not (r < 95 and g < 95 and b < 95):
                    continue
                stack = [(x, y)]
                seen.add((x, y))
                min_x = max_x = x
                min_y = max_y = y
                area = 0
                while stack:
                    cx, cy = stack.pop()
                    area += 1
                    min_x = min(min_x, cx)
                    max_x = max(max_x, cx)
                    min_y = min(min_y, cy)
                    max_y = max(max_y, cy)
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if nx < x_min or nx >= x_max or ny < y_min or ny >= y_max:
                            continue
                        if (nx, ny) in seen:
                            continue
                        rr, gg, bb = pixels[nx, ny]
                        if rr < 95 and gg < 95 and bb < 95:
                            seen.add((nx, ny))
                            stack.append((nx, ny))
                blob_width = max_x - min_x + 1
                blob_height = max_y - min_y + 1
                if (
                    area >= min_area
                    and blob_width >= int(width * 0.07)
                    and blob_height >= int(height * 0.018)
                    and 1.5 <= (blob_width / max(1, blob_height)) <= 4.5
                ):
                    centers.append(((min_x + max_x) // 2, (min_y + max_y) // 2))
        return sorted(centers, key=lambda point: point[1])

    def tap_task_action(self, action_texts: list[str], target: str) -> str:
        """Tap a pending task button, including buttons below the 758-px UI clip.

        The activity page's pending action labels appear in the same vertical
        order as its dark pill buttons.  Take the labels from the accessibility
        text (which is complete) and map the target index to the screenshot
        button positions.
        """
        items = self.list_items()
        labels = [
            str(item.get("label", "")).strip()
            for item in items
            if str(item.get("label", "")).strip() in set(action_texts)
        ]
        if target not in labels:
            raise RunnerError(f"活动页没有找到待执行任务按钮: {target}")
        target_items = [
            item for item in items
            if str(item.get("label", "")).strip() == target
            and int(item.get("width", 0)) > 0
            and int(item.get("height", 0)) > 0
        ]
        if target_items:
            return self.tap(target, using="name")
        index = labels.index(target)
        image = self._screenshot_image()
        centers = self._dark_action_buttons(image)
        if len(centers) != len(labels):
            raise RunnerError(
                "任务按钮识别数量不一致: "
                f"文字 {len(labels)} 个，截图中深色按钮 {len(centers)} 个；"
                "请把活动页滚动到任务列表完整可见后重试。"
            )
        x, y = centers[index]
        return self.tap_points(x, y)

    def _blue_text_bands(self, image) -> list[tuple[int, int]]:
        """Locate blue link text lines in a chat screenshot (lower half safe)."""
        width, height = image.size
        pixels = image.load()
        points: list[tuple[int, int]] = []
        for y in range(int(height * 0.08), int(height * 0.93)):
            for x in range(int(width * 0.03), int(width * 0.97)):
                r, g, b = pixels[x, y]
                if b > 120 and b - r > 30 and b - g > 15 and g > 70:
                    points.append((x, y))
        if not points:
            return []
        rows = sorted({y for _x, y in points})
        bands: list[tuple[int, int]] = []
        start = previous = rows[0]
        for yy in rows[1:]:
            if yy - previous > 6:
                bands.append((start, previous))
                start = yy
            previous = yy
        bands.append((start, previous))

        centers: list[tuple[int, int]] = []
        for top, bottom in bands:
            band_points = [(x, y) for x, y in points if top <= y <= bottom]
            if len(band_points) < 40:
                continue
            xs = [x for x, _y in band_points]
            if max(xs) - min(xs) < 25:
                continue
            centers.append(((min(xs) + max(xs)) // 2, (top + bottom) // 2))
        return sorted(centers, key=lambda point: point[1])

    def tap_chat_activity_link(self) -> str:
        """Open the “欢迎参加…点击查看>” card, including below the UI clip."""
        items = self.list_items()
        visible = [
            item
            for item in items
            if "欢迎参加" in str(item.get("label", ""))
            and int(item.get("width", 0)) > 0
            and int(item.get("height", 0)) > 0
        ]
        if visible:
            return self.tap("欢迎参加", using="contains", x_ratio=0.9, y_ratio=0.5)
        image = self._screenshot_image()
        bands = self._blue_text_bands(image)
        if bands:
            x, y = bands[-1]
            return self.tap_points(x, y)
        if self.scroll_to_text("欢迎参加", direction="down", max_swipes=8, required=False):
            return self.tap("欢迎参加", using="contains", x_ratio=0.9, y_ratio=0.5)
        raise RunnerError("聊天页没有找到活动链接；请确认已发送“青春护粮安”。")

    def swipe(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        *,
        duration: float = 0.35,
    ) -> str:
        display = self.display_id
        ms = max(1, int(float(duration) * 1000))
        self._self_adb(
            [
                "shell",
                f"input -d {display} swipe {int(start_x)} {int(start_y)} {int(end_x)} {int(end_y)} {ms}",
            ],
            timeout=30.0,
        )
        return "swipe"

    def back(self) -> str:
        display = self.display_id
        self._self_adb(["shell", f"input -d {display} keyevent 4"], timeout=30.0)
        return "back"

    # -- clipboard-backed Unicode input ------------------------------------

    def _load_helper_dex(self) -> bytes:
        if self._helper_dex is not None:
            return self._helper_dex
        custom = self._helper_custom
        if custom and custom.lower() != "auto":
            path = Path(custom).expanduser()
            if not path.exists():
                raise RunnerError(f"找不到 clipboard helper DEX: {path}")
            self._helper_dex = path.read_bytes()
        else:
            resource = importlib.resources.files("mifeng_runner").joinpath(
                "assets", "ClipboardSetter.dex"
            )
            try:
                self._helper_dex = resource.read_bytes()
            except FileNotFoundError as exc:
                raise RunnerError(
                    "安装包缺少 assets/ClipboardSetter.dex；请使用完整发布包或运行 android-helper 构建脚本。"
                ) from exc
        return self._helper_dex

    def prepare_clipboard_helper(self, *, force: bool = False) -> str:
        if self._helper_pushed and not force:
            return "clipboard helper ready"
        payload = self._load_helper_dex()
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "ClipboardSetter.dex"
            local.write_bytes(payload)
            push = self._self_adb(
                ["push", str(local), "/data/local/tmp/mifeng_clipboard.dex"],
                timeout=30.0,
            )
            if push.returncode != 0:
                tail = ((push.stderr or push.stdout or "") or "").strip()[-500:]
                raise RunnerError(f"推送 clipboard helper 失败: {tail}")
        self._helper_pushed = True
        return "clipboard helper ready"

    def set_clipboard(self, text: str) -> None:
        self.prepare_clipboard_helper()
        encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
        command = (
            "CLASSPATH=/data/local/tmp/mifeng_clipboard.dex "
            "app_process /data/local/tmp "
            f"com.humblelearner.mifengshell.ClipboardSetter {encoded}"
        )
        proc = self._self_adb(["shell", command], timeout=30.0)
        output = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0 or "CLIPBOARD_SET_OK" not in output:
            raise RunnerError(f"写入 Android 剪贴板失败: {output.strip()[-500:]}")

    def type_text(self, text: str) -> str:
        if not text:
            raise RunnerError("要输入的文字为空")
        self.set_clipboard(text)
        time.sleep(0.15)
        display = self.display_id
        self._self_adb(["shell", f"input -d {display} keyevent 279"], timeout=30.0)
        time.sleep(0.25)
        return f"paste {len(text)} chars"

    # -- navigation helpers ------------------------------------------------

    def current_activity(self) -> str:
        dump = self._self_adb_shell("dumpsys activity activities")
        match = re.search(
            r"topResumedActivity=ActivityRecord\{[^}]*?\s("
            + re.escape(self.package)
            + r"/[^\s}]+)",
            dump or "",
        )
        if match:
            return match.group(1)
        match = re.search(
            r"mResumedActivity: ActivityRecord\{[^}]*?\s("
            + re.escape(self.package)
            + r"/[^\s}]+)",
            dump or "",
        )
        return match.group(1) if match else ""

    def go_home(self, *, max_attempts: int = 6) -> str:
        for _ in range(max(1, int(max_attempts))):
            activity = self.current_activity()
            if "biz.home.MainActivity" in activity:
                return activity
            self.back()
            time.sleep(0.9)
        activity = self.current_activity()
        if "biz.home.MainActivity" in activity:
            return activity
        # If back exited the app, try to bring it forward via Androws.
        if self.auto_focus and self.focus_app():
            time.sleep(1.0)
            activity = self.current_activity()
            if "biz.home.MainActivity" in activity:
                return activity
        raise RunnerError("没有回到网易小蜜蜂首页；请先在应用宝里打开首页后重试。")

    def scroll_to_text(
        self,
        text: str,
        *,
        direction: str = "up",
        max_swipes: int = 6,
        required: bool = True,
        using: str = "contains",
    ) -> bool:
        width, height = self.display_size()
        for attempt in range(max(0, int(max_swipes)) + 1):
            items = self.list_items()
            matches = self._visible_matches(items, text, using)
            if any(
                int(item.get("width", 0)) > 0 and int(item.get("height", 0)) > 0
                for item in matches
            ):
                return True
            if attempt == max_swipes:
                break
            if direction == "down":
                self.swipe(
                    int(width * 0.5),
                    int(height * 0.33),
                    int(width * 0.5),
                    int(height * 0.7),
                    duration=0.35,
                )
            else:
                self.swipe(
                    int(width * 0.5),
                    int(height * 0.72),
                    int(width * 0.5),
                    int(height * 0.3),
                    duration=0.35,
                )
            time.sleep(0.7)
        if required:
            raise RunnerError(f"滚动后仍没有看到文字: {text}")
        return False

    def _hive_selected(self, items: list[dict[str, Any]], hive_name: str) -> bool:
        """Whether the publish page header currently shows the selected hive."""
        return any(
            item.get("label", "").strip() == hive_name
            and int(item.get("width", 0)) > 0
            and int(item.get("height", 0)) > 0
            and int(item.get("y", 999)) < 200
            and int(item.get("x", 999)) < 300
            for item in items
        )

    @staticmethod
    def _hive_sheet_markers(items_or_labels: Any) -> bool:
        labels = [
            str(item.get("label", "")).strip()
            if isinstance(item, dict)
            else str(item).strip()
            for item in items_or_labels
        ]
        return (
            "加入蜂巢" in labels
            or "不发布到任何蜂巢" in labels
            or "选择蜂巢标题" in labels
        )

    def ensure_hive(self, hive_name: str = "社团") -> str:
        """Select the publish destination hive in the Android note composer.

        The first-time selector is a horizontal carousel of hives (宠物 / 生活 /
        社团).  After a hive has been joined, the same button opens a vertical
        list whose bottom-half controls are outside the 758-px accessibility
        viewport.  The tested layout is handled for both variants.  Opening
        and joining can take longer than one frame, so wait for the sheet to
        close instead of accepting a zero-bounds label from inside the sheet.
        """
        items = self.list_items()
        if self._hive_selected(items, hive_name):
            return hive_name

        self.tap("publishHive", using="id")

        # Wait for the selector sheet to actually be laid out.
        deadline = time.monotonic() + 8.0
        labels: list[str] = []
        while time.monotonic() < deadline:
            time.sleep(0.6)
            items = self.list_items()
            labels = [str(item.get("label", "")).strip() for item in items]
            if self._hive_sheet_markers(labels):
                break
        if not self._hive_sheet_markers(labels):
            if self._hive_selected(self.list_items(), hive_name):
                return hive_name
            raise RunnerError("蜂巢选择器没有打开；请检查当前发布页。")

        for _attempt in range(3):
            items = self.list_items()
            labels = [str(item.get("label", "")).strip() for item in items]
            if not self._hive_sheet_markers(labels):
                break
            if "加入蜂巢" in labels:
                # First-time carousel.  In the verified layout 社团 is the
                # third card and its "加入并选择" button sits here.
                time.sleep(0.5)
                self.tap_xy(0.897, 0.890)
            else:
                # Hive list.  Count "选择" rows before the target label, then
                # derive the row's selector button from the verified 36-dp grid.
                select_count = 0
                row_index = None
                for label in labels:
                    if label == "选择":
                        select_count += 1
                    elif label == hive_name:
                        row_index = select_count
                        break
                if row_index is None:
                    raise RunnerError(f"蜂巢选择器里没有找到“{hive_name}”")
                y_ratio = 844.0 / 1348.0 + row_index * (99.0 / 1348.0)
                self.tap_xy(677.0 / 758.0, y_ratio)

            # Wait for the join/select network call and the sheet dismissal.
            check_deadline = time.monotonic() + 8.0
            while time.monotonic() < check_deadline:
                time.sleep(0.6)
                verify_items = self.list_items()
                verify_labels = [
                    str(item.get("label", "")).strip() for item in verify_items
                ]
                if self._hive_selected(verify_items, hive_name) and not self._hive_sheet_markers(verify_labels):
                    return hive_name
                if not self._hive_sheet_markers(verify_labels):
                    break

        verify_items = self.list_items()
        verify_labels = [str(item.get("label", "")).strip() for item in verify_items]
        if self._hive_selected(verify_items, hive_name) and not self._hive_sheet_markers(verify_labels):
            return hive_name
        raise RunnerError(f"选择蜂巢“{hive_name}”后没有回到发布页；请检查当前界面。")

    # -- diagnostics -------------------------------------------------------

    def clipboard_self_test(self) -> bool:
        self.prepare_clipboard_helper()
        marker = "mifeng-runner-clipboard-check"
        self.set_clipboard(marker)
        return True
