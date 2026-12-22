"""Android phone control helpers over USB/Wi-Fi ADB + uiautomator2.

Mirrors SideTap's iOS `phone_harness.helpers` API so AI agents can drive
Android devices with the exact same mental model:
  - ocr() / compact() -> real accessibility UI tree with center pixel coords
  - tap(x, y) / tap_text("...") / long_press() / swipe() / scroll() / back()
  - type_text("中文") / set_field_text(...) -> supports Chinese via uiautomator2
  - open_app("微信") / close_app("淘宝") -> built-in Chinese app package map
  - doctor() -> diagnose ADB, uiautomator2, and USB debugging status
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# ---- Common Android package names (Chinese + system) -----------------------

ANDROID_PACKAGES: dict[str, str] = {
    # 系统常用
    "设置": "com.android.settings",
    "浏览器": "com.android.chrome",
    "Chrome": "com.android.chrome",
    # 社交与办公
    "微信": "com.tencent.mm",
    "QQ": "com.tencent.mobileqq",
    "小红书": "com.xingin.xhs",
    "微博": "com.sina.weibo",
    "知乎": "com.zhihu.android",
    "钉钉": "com.alibaba.android.rimet",
    "飞书": "com.ss.android.lark",
    "企业微信": "com.tencent.wework",
    "Telegram": "org.telegram.messenger",
    # 购物与生活
    "淘宝": "com.taobao.taobao",
    "天猫": "com.tmall.wireless",
    "闲鱼": "com.taobao.idlefish",
    "京东": "com.jingdong.app.mall",
    "拼多多": "com.xunmeng.pinduoduo",
    "美团": "com.sankuai.meituan",
    "大众点评": "com.dianping.v1",
    "饿了么": "me.ele",
    "菜鸟": "com.cainiao.wireless",
    "顺丰速运": "com.sf.activity",
    "米家": "com.xiaomi.smarthome",
    "大麦": "cn.damai",
    "猫眼": "com.sankuai.movie",
    "淘票票": "com.taobao.movie.android",
    # 支付与出行
    "支付宝": "com.eg.android.AlipayGphone",
    "云闪付": "com.unionpay",
    "数字人民币": "cn.gov.pbc.dcep",
    "高德地图": "com.autonavi.minimap",
    "百度地图": "com.baidu.BaiduMap",
    "滴滴出行": "com.sdu.didi.psnger",
    "铁路12306": "com.MobileTicket",
    "携程": "ctrip.android.view",
    "交管12123": "com.tmri.app.main",
    # 影音与效率 / AI
    "抖音": "com.ss.android.ugc.aweme",
    "快手": "com.smile.gifmaker",
    "快手极速版": "com.kuaishou.nebula",
    "哔哩哔哩": "tv.danmaku.bili",
    "网易云音乐": "com.netease.cloudmusic",
    "QQ音乐": "com.tencent.qqmusic",
    "优酷": "com.youku.phone",
    "芒果TV": "com.hunantv.imgo.activity",
    "夸克": "com.quark.browser",
    "豆包": "com.larus.nova",
    "通义": "com.aliyun.tongyi",
    "剪映": "com.lemon.lv",
    "醒图": "com.xt.retouch",
    "学习通": "com.chaoxing.mobile",
    "小黑盒": "com.max.xiaoheihe",
    "YouTube": "com.google.android.youtube",
    "ChatGPT": "com.openai.chatgpt",
}

ANDROID_ALIASES: dict[str, str] = {
    "settings": "com.android.settings",
    "chrome": "com.android.chrome",
    "wechat": "com.tencent.mm",
    "weixin": "com.tencent.mm",
    "qq": "com.tencent.mobileqq",
    "alipay": "com.eg.android.AlipayGphone",
    "支付寶": "com.eg.android.AlipayGphone",
    "taobao": "com.taobao.taobao",
    "tmall": "com.tmall.wireless",
    "xianyu": "com.taobao.idlefish",
    "jd": "com.jingdong.app.mall",
    "jingdong": "com.jingdong.app.mall",
    "pdd": "com.xunmeng.pinduoduo",
    "pinduoduo": "com.xunmeng.pinduoduo",
    "douyin": "com.ss.android.ugc.aweme",
    "xhs": "com.xingin.xhs",
    "xiaohongshu": "com.xingin.xhs",
    "小紅書": "com.xingin.xhs",
    "bilibili": "tv.danmaku.bili",
    "b站": "tv.danmaku.bili",
    "bili": "tv.danmaku.bili",
    "meituan": "com.sankuai.meituan",
    "dianping": "com.dianping.v1",
    "eleme": "me.ele",
    "amap": "com.autonavi.minimap",
    "高德": "com.autonavi.minimap",
    "didi": "com.sdu.didi.psnger",
    "滴滴": "com.sdu.didi.psnger",
    "12306": "com.MobileTicket",
    "12123": "com.tmri.app.main",
    "netease": "com.netease.cloudmusic",
    "网易云": "com.netease.cloudmusic",
    "qqmusic": "com.tencent.qqmusic",
    "zhihu": "com.zhihu.android",
    "weibo": "com.sina.weibo",
    "dingtalk": "com.alibaba.android.rimet",
    "feishu": "com.ss.android.lark",
    "lark": "com.ss.android.lark",
    "wecom": "com.tencent.wework",
    "quark": "com.quark.browser",
    "doubao": "com.larus.nova",
    "千问": "com.aliyun.tongyi",
    "顺丰": "com.sf.activity",
    "mihome": "com.xiaomi.smarthome",
    "tg": "org.telegram.messenger",
    "telegram": "org.telegram.messenger",
    "youtube": "com.google.android.youtube",
    "chatgpt": "com.openai.chatgpt",
}

_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_device = None
_device_serial: str | None = None
_ime_ready = False


def adb_path() -> str | None:
    return shutil.which("adb")


def _adb(args: list[str], timeout: float = 15.0) -> subprocess.CompletedProcess:
    exe = adb_path()
    if not exe:
        raise RuntimeError("adb not found on PATH. Install Android Platform-Tools.")
    return subprocess.run(
        [exe, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )


def devices() -> list[dict[str, str]]:
    """List connected Android devices: [{'serial': ..., 'state': 'device'|'unauthorized'|...}]."""
    proc = _adb(["devices"])
    out: list[dict[str, str]] = []
    for line in proc.stdout.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2:
            out.append({"serial": parts[0], "state": parts[1]})
    return out


def _pick_serial(preferred: str | None = None) -> str | None:
    if preferred:
        return preferred
    env_serial = os.environ.get("ANDROID_SERIAL", "").strip()
    if env_serial:
        return env_serial
    ready = [d["serial"] for d in devices() if d["state"] == "device"]
    if not ready:
        return None
    if len(ready) == 1:
        return ready[0]
    # Prefer USB if available, otherwise first Wi-Fi device
    usb = [s for s in ready if ":" not in s]
    return usb[0] if usb else ready[0]


def connect(serial: str | None = None):
    """Connect to the Android device via uiautomator2 (cached, auto-switches USB/Wi-Fi)."""
    global _device, _device_serial
    target = _pick_serial(serial)
    if _device is not None and target is not None and target == _device_serial:
        return _device
    import uiautomator2 as u2

    _device = u2.connect(target) if target else u2.connect()
    _device_serial = _device.serial
    return _device


def get_device_ip(serial: str | None = None) -> str | None:
    """Return the Android device's local Wi-Fi IPv4 address via adb."""
    s = serial or _pick_serial()
    prefix = ["-s", s] if s else []
    for cmd in (["shell", "ip", "route"], ["shell", "ip", "-f", "inet", "addr", "show", "wlan0"]):
        proc = _adb(prefix + cmd, timeout=10.0)
        if proc.returncode != 0:
            continue
        m = re.search(r"\bsrc\s+(\d+\.\d+\.\d+\.\d+)\b", proc.stdout)
        if m:
            return m.group(1)
        m = re.search(r"\binet\s+(\d+\.\d+\.\d+\.\d+)/", proc.stdout)
        if m:
            return m.group(1)
    return None


def wifi_setup(port: int = 5555) -> str:
    """Switch a USB-connected Android device to ADB over Wi-Fi and connect."""
    global _device, _device_serial
    ready = [d["serial"] for d in devices() if d["state"] == "device"]
    usb = [s for s in ready if ":" not in s]
    if not usb:
        wifi = [s for s in ready if ":" in s]
        if wifi:
            return wifi[0]
        raise RuntimeError("未检测到通过 USB 连接的安卓设备，请先插线并开启 USB 调试。")
    serial = usb[0]
    ip = get_device_ip(serial)
    if not ip:
        raise RuntimeError("无法获取手机 Wi-Fi IP，请确认手机已连接与电脑相同的 Wi-Fi。")
    proc = _adb(["-s", serial, "tcpip", str(port)], timeout=15.0)
    if proc.returncode != 0:
        raise RuntimeError(f"开启 tcpip {port} 失败: {(proc.stderr or proc.stdout).strip()}")
    time.sleep(1.5)
    addr = f"{ip}:{port}"
    cproc = _adb(["connect", addr], timeout=15.0)
    out = (cproc.stdout + " " + cproc.stderr).strip()
    if "connected to" not in out.lower() and "already connected" not in out.lower():
        raise RuntimeError(f"无线连接 {addr} 失败: {out}")
    _device = None
    _device_serial = None
    return addr


def wifi_pair(addr: str, code: str) -> str:
    """Pair with Android 11+ wireless debugging using IP:pair_port and 6-digit code."""
    proc = _adb(["pair", addr.strip(), code.strip()], timeout=20.0)
    out = (proc.stdout + " " + proc.stderr).strip()
    if proc.returncode != 0 and "successfully paired" not in out.lower():
        raise RuntimeError(f"无线配对失败: {out}")
    return out


def wifi_connect(addr: str) -> str:
    """Connect to an Android device over Wi-Fi (IP:port)."""
    global _device, _device_serial
    target = addr.strip()
    if not target:
        raise RuntimeError("请填写手机的 IP:端口（例如 192.168.1.100:5555）")
    if ":" not in target:
        target = f"{target}:5555"
    proc = _adb(["connect", target], timeout=15.0)
    out = (proc.stdout + " " + proc.stderr).strip()
    if "connected to" not in out.lower() and "already connected" not in out.lower():
        raise RuntimeError(f"无线连接失败: {out}")
    _device = None
    _device_serial = None
    return target


def wifi_disconnect(addr: str | None = None) -> str:
    """Disconnect a specific Wi-Fi ADB target or all Wi-Fi targets."""
    global _device, _device_serial
    args = ["disconnect", addr.strip()] if addr else ["disconnect"]
    proc = _adb(args, timeout=10.0)
    _device = None
    _device_serial = None
    return (proc.stdout + " " + proc.stderr).strip()


# ---- Perception ------------------------------------------------------------


def screen_info() -> dict[str, Any]:
    w, h = connect().window_size()
    return {"width": w, "height": h, "units": "pixels"}


def screenshot(path: str | None = None) -> bytes:
    """Capture PNG screenshot. Saves to `path` if given, returns PNG bytes."""
    import io

    img = connect().screenshot()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(data)
    return data


_LAST_SCREEN: list[dict[str, Any]] | None = None


def cached_screen() -> list[dict[str, Any]] | None:
    """Return the most recent ocr() rows without hitting the device again."""
    return _LAST_SCREEN


def _load_engine():
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from phone_harness import engine

    return engine


def ocr() -> list[dict[str, Any]]:
    """Parse Android accessibility hierarchy into flat elements with center pixel coords."""
    global _LAST_SCREEN
    xml_str = connect().dump_hierarchy(compressed=False)
    root = ET.fromstring(xml_str)
    rows: list[dict[str, Any]] = []
    for node in root.iter("node"):
        text = (node.attrib.get("text") or "").strip()
        desc = (node.attrib.get("content-desc") or "").strip()
        label = text or desc
        if not label:
            continue
        m = _BOUNDS_RE.match(node.attrib.get("bounds", ""))
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0:
            continue
        cls = node.attrib.get("class", "").rsplit(".", 1)[-1]
        rows.append(
            {
                "text": label,
                "x": round((x1 + x2) / 2, 1),
                "y": round((y1 + y2) / 2, 1),
                "type": cls,
                "clickable": node.attrib.get("clickable") == "true",
                "rect": {"x": x1, "y": y1, "width": w, "height": h},
            }
        )
    _LAST_SCREEN = rows
    return rows


def compact(rows: list[dict[str, Any]], limit: int = 80) -> list[dict[str, Any]]:
    """Deduplicate identical text at nearly the same position and strip rect."""
    seen: set[tuple[str, int, int]] = set()
    out: list[dict[str, Any]] = []
    for r in rows:
        key = (r["text"], int(r["x"] // 15), int(r["y"] // 15))
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "text": r["text"],
                "x": r["x"],
                "y": r["y"],
                "type": r["type"],
            }
        )
        if len(out) >= limit:
            break
    return out


def find_text(query: str) -> list[dict[str, Any]]:
    q = query.lower().strip()
    return [r for r in ocr() if q in r["text"].lower()]


def wait_for_text(query: str, timeout: float = 10.0, interval: float = 0.5) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        hits = find_text(query)
        if hits:
            return hits[0]
        time.sleep(interval)
    raise TimeoutError(f"Text {query!r} not found within {timeout}s")


def wait_stable(timeout: float = 4.0, interval: float = 0.5) -> None:
    """Wait until two consecutive UI dumps have the same text signature."""
    deadline = time.monotonic() + timeout
    prev: list[str] | None = None
    while time.monotonic() < deadline:
        cur = [r["text"] for r in ocr()]
        if prev is not None and cur == prev:
            return
        prev = cur
        time.sleep(interval)


# ---- Actions ---------------------------------------------------------------


def tap(x: float, y: float) -> None:
    connect().click(int(round(x)), int(round(y)))


def tap_batch(points: list[tuple[float, float]], gap_s: float = 0.05) -> int:
    """Execute a rapid burst of pixel taps on Android."""
    if not points:
        return 0
    d = connect()
    for i, (x, y) in enumerate(points):
        d.click(int(round(x)), int(round(y)))
        if gap_s > 0 and i + 1 < len(points):
            time.sleep(gap_s)
    return len(points)


def tap_text(query: str, index: int = 0, remember: bool = True) -> dict[str, Any]:
    hits = find_text(query)
    if not hits:
        raise RuntimeError(f"Text {query!r} not found on screen.")
    target = hits[min(index, len(hits) - 1)]
    tap(target["x"], target["y"])
    if remember and index == 0:
        try:
            cur = current_app() or {}
            _load_engine().remember_element(
                "android",
                cur.get("package") or "unknown",
                query,
                target["x"],
                target["y"],
                target.get("type", ""),
                page_ctx=cur.get("activity") or "",
            )
        except Exception:
            pass
    return target


def long_press(x: float, y: float, seconds: float = 1.0) -> None:
    connect().long_click(int(round(x)), int(round(y)), duration=seconds)


def swipe(x1: float, y1: float, x2: float, y2: float, seconds: float = 0.3) -> None:
    connect().swipe(
        int(round(x1)),
        int(round(y1)),
        int(round(x2)),
        int(round(y2)),
        duration=max(seconds, 0.05),
    )


def scroll(direction: str = "down", amount: float = 0.45) -> None:
    info = screen_info()
    w, h = info["width"], info["height"]
    cx, cy = w / 2, h / 2
    dx = dy = 0.0
    if direction == "down":
        dy = -h * amount
    elif direction == "up":
        dy = h * amount
    elif direction == "right":
        dx = -w * amount
    elif direction == "left":
        dx = w * amount
    else:
        raise ValueError(f"Unknown direction: {direction!r}")
    swipe(cx - dx / 2, cy - dy / 2, cx + dx / 2, cy + dy / 2, seconds=0.35)


def back() -> None:
    connect().press("back")


def press_home() -> None:
    connect().press("home")


def recent_apps() -> None:
    connect().press("recent")


def wake() -> None:
    connect().screen_on()


def lock() -> None:
    connect().screen_off()


def type_text(text: str) -> None:
    """Fast Chinese/English input via cached FastInputIME broadcast (~50ms).

    Avoids uiautomator2.send_keys()'s slow setClipboard SecurityException and
    repeated `settings get` IME checks on every call.
    """
    global _ime_ready
    import base64

    d = connect()
    if not _ime_ready:
        d.set_input_ime(True)
        _ime_ready = True
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    try:
        d._must_broadcast("ADB_KEYBOARD_INPUT_TEXT", {"text": b64})
    except Exception:
        # User may have switched IME manually; re-arm once and retry.
        _ime_ready = False
        d.set_input_ime(True)
        _ime_ready = True
        d._must_broadcast("ADB_KEYBOARD_INPUT_TEXT", {"text": b64})


def clear_text() -> None:
    """Fast clear focused input box via FastInputIME."""
    global _ime_ready
    d = connect()
    if not _ime_ready:
        d.set_input_ime(True)
        _ime_ready = True
    try:
        d._must_broadcast("ADB_KEYBOARD_CLEAR_TEXT")
    except Exception:
        d.clear_text()


def send_chat(text: str, send_pos: tuple[float, float] | None = None) -> None:
    """Fast type + send in one shot (~150ms total).

    If `send_pos` is given, taps that coordinate right after typing; otherwise
    looks for a visible '发送' / 'Send' button, or falls back to Enter.
    """
    type_text(text)
    if send_pos:
        tap(send_pos[0], send_pos[1])
        return
    d = connect()
    # Try native selector first (very fast, no full XML dump needed)
    for label in ("发送", "Send"):
        btn = d(text=label)
        if btn.exists(timeout=0.15):
            btn.click()
            return
    # Fallback for WeChat / apps hiding UI tree: tap bottom-right send area
    # when keyboard/IME bar is up, or press Enter.
    d.press("enter")


def set_field_text(field: dict[str, Any] | str, text: str) -> None:
    """Tap the field (dict from ocr() or text query), clear it, and type `text`."""
    if isinstance(field, dict):
        tap(field["x"], field["y"])
    else:
        tap_text(field)
    time.sleep(0.15)
    clear_text()
    type_text(text)


def get_clipboard() -> str:
    return connect().clipboard or ""


def set_clipboard(text: str) -> None:
    connect().set_clipboard(text)


# ---- Apps ------------------------------------------------------------------


def _resolve_package(name: str) -> str:
    key = name.lower().strip()
    known = {k.lower(): v for k, v in ANDROID_PACKAGES.items()}
    known.update({k.lower(): v for k, v in ANDROID_ALIASES.items()})
    if key in known:
        return known[key]
    if "." in name and " " not in name.strip():
        return name.strip()
    raise RuntimeError(
        f"Unknown Android app {name!r}. Pass a package name (e.g. 'com.tencent.mm') "
        "or check installed packages with list_apps()."
    )


def current_app() -> dict[str, Any]:
    return connect().app_current()


def list_apps() -> list[str]:
    """List installed third-party Android package names."""
    proc = _adb(["shell", "pm", "list", "packages", "-3"])
    return sorted(
        line.split(":", 1)[1].strip()
        for line in proc.stdout.splitlines()
        if line.startswith("package:")
    )


def open_app(name: str, wait_seconds: float = 0.0) -> None:
    pkg = _resolve_package(name)
    d = connect()
    d.app_start(pkg, stop=False)
    if wait_seconds > 0:
        d.app_wait(pkg, timeout=wait_seconds)


def close_app(name: str) -> None:
    pkg = _resolve_package(name)
    connect().app_stop(pkg)


# ---- Diagnostics -----------------------------------------------------------


def doctor() -> int:
    ok_all = True
    exe = adb_path()
    if exe:
        print(f"[PASS] adb installed: {exe}")
    else:
        print("[FAIL] adb installed: adb not found on PATH")
        ok_all = False

    try:
        from importlib.metadata import version as _pkg_version

        import uiautomator2 as _u2  # noqa: F401

        print(f"[PASS] uiautomator2 installed: {_pkg_version('uiautomator2')}")
    except Exception as exc:
        print(f"[FAIL] uiautomator2 installed: {exc}")
        print("       fix: py -m pip install uiautomator2")
        ok_all = False

    devs = devices() if exe else []
    ready = [d for d in devs if d["state"] == "device"]
    if ready:
        mode = "Wi-Fi" if ":" in ready[0]["serial"] else "USB"
        print(f"[PASS] Android ({mode}): connected ({ready[0]['serial']})")
        try:
            d = connect(ready[0]["serial"])
            info = d.info
            print(
                f"[PASS] uiautomator2 ready: {info.get('productName', 'Android')} "
                f"({info.get('displayWidth')}x{info.get('displayHeight')})"
            )
        except Exception as exc:
            print(f"[FAIL] uiautomator2 ready: {exc}")
            print(
                "       fix: 请在手机开发者选项中开启“USB 调试（安全设置） / 允许通过 USB 模拟点击”"
            )
            ok_all = False
    elif devs:
        print(f"[FAIL] Android on USB: device state is {devs[0]['state']!r}")
        print("       fix: 请解锁安卓手机并在弹窗中勾选“一律允许使用这台计算机进行调试”并点击确定。")
        ok_all = False
    else:
        print("[FAIL] Android on USB: 未检测到已连接的安卓设备")
        print(
            "       fix: 用 USB 数据线连接安卓手机，在“开发者选项”中开启“USB 调试”（小米/OPPO/vivo 请同时开启“USB 调试（安全设置）”）。"
        )
        ok_all = False

    if ok_all:
        print("\nAll green. Android 控制环境已就绪。")
        return 0
    return 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "doctor"
    if cmd == "doctor":
        sys.exit(doctor())
    elif cmd == "devices":
        print(devices())
    elif cmd == "ocr":
        for row in compact(ocr()):
            print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
    elif cmd == "find" and len(sys.argv) >= 3:
        for row in compact(find_text(" ".join(sys.argv[2:]))):
            print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
    elif cmd == "app":
        import json

        print(json.dumps(current_app(), ensure_ascii=False))
    elif cmd == "open" and len(sys.argv) >= 3:
        open_app(" ".join(sys.argv[2:]))
        print(f"Opened {' '.join(sys.argv[2:])}")
    elif cmd == "close" and len(sys.argv) >= 3:
        close_app(" ".join(sys.argv[2:]))
        print(f"Closed {' '.join(sys.argv[2:])}")
    elif cmd == "tap" and len(sys.argv) >= 4:
        tap(float(sys.argv[2]), float(sys.argv[3]))
        print(f"Tapped ({sys.argv[2]}, {sys.argv[3]})")
    elif cmd == "tap-text" and len(sys.argv) >= 3:
        target = " ".join(sys.argv[2:])
        el = tap_text(target)
        print(f"Tapped {target!r} -> ({el['x']}, {el['y']})")
    elif cmd == "long-press" and len(sys.argv) >= 4:
        sec = float(sys.argv[4]) if len(sys.argv) >= 5 else 1.0
        long_press(float(sys.argv[2]), float(sys.argv[3]), seconds=sec)
        print(f"Long-pressed ({sys.argv[2]}, {sys.argv[3]}) for {sec}s")
    elif cmd == "swipe" and len(sys.argv) >= 6:
        sec = float(sys.argv[6]) if len(sys.argv) >= 7 else 0.3
        swipe(
            float(sys.argv[2]),
            float(sys.argv[3]),
            float(sys.argv[4]),
            float(sys.argv[5]),
            seconds=sec,
        )
        print("Swiped")
    elif cmd == "scroll":
        direction = sys.argv[2] if len(sys.argv) >= 3 else "down"
        scroll(direction)
        print(f"Scrolled {direction}")
    elif cmd == "back":
        back()
        print("Back")
    elif cmd == "home":
        press_home()
        print("Home")
    elif cmd == "recent":
        recent_apps()
        print("Recent apps")
    elif cmd == "type" and len(sys.argv) >= 3:
        type_text(" ".join(sys.argv[2:]))
        print("Typed")
    elif cmd == "clip-get":
        print(get_clipboard())
    elif cmd == "clip-set" and len(sys.argv) >= 3:
        set_clipboard(" ".join(sys.argv[2:]))
        print("Clipboard updated")
    elif cmd == "shot":
        default_shot = str(Path(__file__).resolve().parents[1] / "tmp" / "android_shot.png")
        out = sys.argv[2] if len(sys.argv) >= 3 else default_shot
        screenshot(out)
        print(out)
    elif cmd == "smart-tap" and len(sys.argv) >= 3:
        import json

        rest = sys.argv[2:]
        fast = False
        if rest and rest[0] == "--fast":
            fast = True
            rest = rest[1:]
        res = _load_engine().smart_tap_android(" ".join(rest), verify_change=not fast)
        print(json.dumps(res, ensure_ascii=False))
    elif cmd == "memory":
        import json

        print(json.dumps(_load_engine().list_memory(platform="android"), indent=2, ensure_ascii=False))
    elif cmd == "memory-clear":
        import json

        app_id = sys.argv[2] if len(sys.argv) >= 3 else None
        deleted = _load_engine().clear_memory(platform="android", app_id=app_id)
        print(json.dumps({"deleted": deleted, "platform": "android", "app_id": app_id}, ensure_ascii=False))
    elif cmd == "stats":
        import json

        print(json.dumps(_load_engine().get_stats(), indent=2, ensure_ascii=False))
    elif cmd == "skills":
        import json

        print(json.dumps(_load_engine().list_skills(), indent=2, ensure_ascii=False))
    elif cmd == "wifi":
        port = int(sys.argv[2]) if len(sys.argv) >= 3 else 5555
        try:
            addr = wifi_setup(port)
            print(f"[OK] 安卓无线调试已连接: {addr}")
            print("现在可以直接拔掉 USB 数据线，继续使用 http://127.0.0.1:8771 或脚本控制。")
        except Exception as exc:
            print(f"[FAIL] {exc}")
            sys.exit(1)
    elif cmd == "wifi-pair" and len(sys.argv) >= 4:
        try:
            print(wifi_pair(sys.argv[2], sys.argv[3]))
        except Exception as exc:
            print(f"[FAIL] {exc}")
            sys.exit(1)
    elif cmd == "wifi-connect" and len(sys.argv) >= 3:
        try:
            addr = wifi_connect(sys.argv[2])
            print(f"[OK] 已连接无线设备: {addr}")
        except Exception as exc:
            print(f"[FAIL] {exc}")
            sys.exit(1)
    elif cmd == "wifi-disconnect":
        addr = sys.argv[2] if len(sys.argv) >= 3 else None
        print(wifi_disconnect(addr) or "已断开无线连接")
    else:
        print(
            "Usage: android-harness.cmd "
            "[doctor | devices | ocr | find <text> | app | open <app> | close <app> | "
            "tap <x> <y> | tap-text <text> | long-press <x> <y> [s] | swipe <x1> <y1> <x2> <y2> [s] | "
            "scroll [down|up|left|right] | back | home | recent | type <text> | clip-get | clip-set <text> | shot [path] | "
            "wifi [port] | wifi-pair <ip:port> <code> | wifi-connect <ip:port> | wifi-disconnect]"
        )
