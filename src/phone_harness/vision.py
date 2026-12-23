"""Local screenshot OCR, screen-layer/ad detection, and generic popup closer.

Complements WDA's accessibility-tree `helpers.ocr()` for screens where iOS exposes
no useful element tree (mini-games, canvas UIs, video ads, ad landing pages, popups).

All coordinates returned by this module are in **iOS points** (matching `helpers.tap`),
converted automatically from screenshot pixels using `helpers.screen_info()`.
For Android screenshots, pass `win_size=(w, h)` equal to the image dimensions (or
`platform="android"`).

Uses `rapidocr-onnxruntime` (local ONNX models, zero cloud calls, ~200-500ms/frame).
"""

from __future__ import annotations

import io
import re
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

_OCR_LOCK = threading.Lock()
_OCR_ENGINE: Any = None

# Default iPhone logical point size fallback when testing offline on saved PNGs.
_DEFAULT_IOS_POINTS = (393.0, 852.0)

# Layer-classification keyword tables (simplified + traditional Chinese + English).
_AD_CONFIRM_KEYS = (
    "继续观看",
    "繼續觀看",
    "放弃奖励",
    "放棄獎勵",
    "再看",
    "确定离开",
    "確定離開",
    "残忍离开",
    "殘忍離開",
    "坚持退出",
    "堅持退出",
    "看完整视频",
)
_AD_REWARD_DONE_KEYS = (
    "领取成功",
    "領取成功",
    "已获得奖励",
    "已獲得獎勵",
    "奖励已发放",
    "獎勵已發放",
    "可领取奖励",
    "可領取獎勵",
    "已领取奖励",
)
_AD_VIDEO_KEYS = (
    "秒后可领",
    "秒後可領",
    "秒后领取",
    "秒後領取",
    "秒可领",
    "后可获得奖励",
    "後可獲得獎勵",
    "广告",
    "廣告",
    "立即下载",
    "立即下載",
    "查看详情",
    "查看詳情",
    "打开应用",
    "打開應用",
    "下载体验",
    "了解更多",
    "点击查看",
    "立即体验",
)
_LANDING_PAGE_KEYS = (
    "当前版本较低",
    "當前版本較低",
    "前往app store",
    "在app store中打开",
    "立即安装",
    "立即安裝",
    "下载app",
    "下載app",
    "打开app",
    "打開app",
    "下载游戏",
    "立即前往",
)
_POPUP_DIALOG_KEYS = (
    "玩转抖音小游戏",
    "一键直达首页入口",
    "一键直达",
    "添加到桌面",
    "添加至主屏幕",
    "我知道了",
    "稍后再说",
    "稍後再說",
    "暂不",
    "暫不",
    "不再提示",
    "以后再说",
    "跳过",
    "跳過",
)

_COUNTDOWN_RE = re.compile(r"(\d{1,3})\s*(?:秒|s|S)(?:后|後|可|内|內)?")

_TEXT_CLOSE_EXACT = {
    "×",
    "✕",
    "✖",
    "✗",
    "✘",
    "╳",
    "x",
    "X",
    "关闭",
    "關閉",
    "跳过",
    "跳過",
    "取消",
    "我知道了",
    "稍后再说",
    "稍後再說",
    "暂不",
    "暫不",
    "放弃",
    "放棄",
    "残忍离开",
    "Close",
    "close",
    "Skip",
    "skip",
    "Dismiss",
    "Cancel",
    "Done",
}
_TEXT_CLOSE_CONTAINS = ("跳过", "跳過", "关闭", "關閉", "我知道了", "稍后再说", "暂不", "残忍离开")


def _get_engine() -> Any:
    global _OCR_ENGINE
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_ENGINE is not None:
            return _OCR_ENGINE
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as exc:
            raise RuntimeError(
                "Local screenshot OCR requires `rapidocr-onnxruntime`. "
                "Install it with: py -m pip install rapidocr-onnxruntime"
            ) from exc
        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _load_image_bgr(
    image: bytes | np.ndarray | Image.Image | None = None,
    path: str | Path | None = None,
    platform: str = "ios",
) -> tuple[np.ndarray, float, float]:
    """Load an image as BGR ndarray and return (bgr, win_w, win_h)."""
    if image is None and path is not None:
        data = Path(path).read_bytes()
        arr = np.frombuffer(data, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError(f"Could not decode image: {path}")
    elif isinstance(image, (bytes, bytearray)):
        arr = np.frombuffer(image, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("Could not decode image bytes")
    elif isinstance(image, Image.Image):
        rgb = np.array(image.convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    elif isinstance(image, np.ndarray):
        bgr = image
    else:
        if platform == "android":
            import sys

            android_dir = str(Path(__file__).resolve().parents[2] / "android")
            if android_dir not in sys.path:
                sys.path.insert(0, android_dir)
            import android_helpers as ah  # type: ignore

            data = ah.screenshot()
        else:
            from . import helpers

            data = helpers.screenshot()
        arr = np.frombuffer(data, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None:
            raise RuntimeError("Failed to decode live screenshot")

    img_h, img_w = bgr.shape[:2]
    if platform == "android":
        return bgr, float(img_w), float(img_h)

    # For iOS: convert screenshot pixels -> logical points.
    if image is None and path is None:
        try:
            from . import helpers

            info = helpers.screen_info()
            return bgr, float(info["width"]), float(info["height"])
        except Exception:
            pass
    # Offline file/bytes: infer 3x/2x scale from common iPhone dimensions.
    if img_w >= 1000:
        return bgr, round(img_w / 3.0, 1), round(img_h / 3.0, 1)
    if img_w >= 640:
        return bgr, round(img_w / 2.0, 1), round(img_h / 2.0, 1)
    return bgr, _DEFAULT_IOS_POINTS[0], _DEFAULT_IOS_POINTS[1]


def px_to_pt(
    x_px: float,
    y_px: float,
    img_size: tuple[int, int],
    win_size: tuple[float, float] = _DEFAULT_IOS_POINTS,
) -> tuple[float, float]:
    """Convert pixel coordinates `(x_px, y_px)` to logical points `(x_pt, y_pt)`."""
    img_w, img_h = img_size
    win_w, win_h = win_size
    return (
        round(x_px * win_w / max(img_w, 1), 1),
        round(y_px * win_h / max(img_h, 1), 1),
    )


def screen_texts(
    image: bytes | np.ndarray | Image.Image | None = None,
    path: str | Path | None = None,
    *,
    platform: str = "ios",
    max_side: int = 1280,
    min_conf: float = 0.45,
    crop: tuple[float, float, float, float] | None = None,
    win_size: tuple[float, float] | None = None,
) -> list[dict[str, Any]]:
    """Run local OCR on a live screenshot (or provided image/path).

    Args:
        image: Optional raw PNG/JPEG bytes, numpy BGR array, or PIL Image.
        path: Optional path to a saved screenshot file.
        platform: 'ios' (returns points) or 'android' (returns pixels).
        max_side: Downscale longest edge before OCR for speed (coords mapped back).
        min_conf: Filter out low-confidence OCR detections.
        crop: Optional (x1, y1, x2, y2) in **points** (or pixels for Android) to OCR
              only a sub-region (much faster, e.g. just an ad header or popup).
        win_size: Optional override (width, height) in logical units.

    Returns:
        Sorted list of dicts:
        `[{"text": str, "x": float, "y": float, "conf": float, "rect": {x, y, w, h}}, ...]`
        where `x, y, rect` are in logical **points** (iOS) or **pixels** (Android).
    """
    bgr, def_w, def_h = _load_image_bgr(image=image, path=path, platform=platform)
    full_h, full_w = bgr.shape[:2]
    out_w, out_h = win_size if win_size else (def_w, def_h)

    off_x_px, off_y_px = 0, 0
    work = bgr
    if crop is not None:
        cx1, cy1, cx2, cy2 = crop
        px1 = max(0, int(round(cx1 * full_w / out_w)))
        py1 = max(0, int(round(cy1 * full_h / out_h)))
        px2 = min(full_w, int(round(cx2 * full_w / out_w)))
        py2 = min(full_h, int(round(cy2 * full_h / out_h)))
        if px2 > px1 and py2 > py1:
            work = bgr[py1:py2, px1:px2]
            off_x_px, off_y_px = px1, py1

    wh, ww = work.shape[:2]
    scale = 1.0
    if max(ww, wh) > max_side:
        scale = max_side / float(max(ww, wh))
        work = cv2.resize(
            work,
            (max(1, int(round(ww * scale))), max(1, int(round(wh * scale)))),
            interpolation=cv2.INTER_AREA,
        )

    engine = _get_engine()
    raw, _ = engine(work)
    if not raw:
        return []

    rows: list[dict[str, Any]] = []
    inv_scale = 1.0 / scale
    sx = out_w / float(max(full_w, 1))
    sy = out_h / float(max(full_h, 1))

    for box, text, conf in raw:
        conf_f = float(conf or 0.0)
        label = (text or "").strip()
        if not label or conf_f < min_conf:
            continue
        xs = [p[0] * inv_scale + off_x_px for p in box]
        ys = [p[1] * inv_scale + off_y_px for p in box]
        x1, x2 = min(xs), max(xs)
        y1, y2 = min(ys), max(ys)
        cx_pt = round(((x1 + x2) / 2.0) * sx, 1)
        cy_pt = round(((y1 + y2) / 2.0) * sy, 1)
        rx = round(x1 * sx, 1)
        ry = round(y1 * sy, 1)
        rw = round((x2 - x1) * sx, 1)
        rh = round((y2 - y1) * sy, 1)
        rows.append(
            {
                "text": label,
                "x": cx_pt,
                "y": cy_pt,
                "conf": round(conf_f, 3),
                "rect": {"x": rx, "y": ry, "w": rw, "h": rh},
            }
        )

    rows.sort(key=lambda r: (round(r["y"] / 12.0), r["x"]))
    return rows


def wait_for_screen_text(
    pattern: str,
    timeout: float = 15.0,
    interval: float = 0.8,
    *,
    platform: str = "ios",
    exact: bool = False,
    vanish: bool = False,
    crop: tuple[float, float, float, float] | None = None,
) -> dict[str, Any]:
    """Poll local screenshot OCR until `pattern` appears (or disappears when `vanish=True`).

    Great for ad countdowns (e.g. `wait_for_screen_text("秒后可领", vanish=True, timeout=40)`)
    or mini-game popups that are invisible to the accessibility tree.
    """
    t0 = time.monotonic()
    deadline = t0 + timeout
    needle = pattern.strip().lower()
    while True:
        rows = screen_texts(platform=platform, crop=crop)
        hits = [
            r
            for r in rows
            if (r["text"].strip().lower() == needle if exact else needle in r["text"].lower())
        ]
        if vanish and not hits:
            return {"ok": True, "vanished": pattern, "elapsed_s": round(time.monotonic() - t0, 2)}
        if not vanish and hits:
            return {"ok": True, "match": hits[0], "all_matches": hits[:5], "elapsed_s": round(time.monotonic() - t0, 2)}
        if time.monotonic() >= deadline:
            state = "did not disappear" if vanish else "did not appear"
            raise TimeoutError(f"Screen text {pattern!r} {state} within {timeout}s")
        time.sleep(interval)


def _strip_luminance(bgr: np.ndarray) -> dict[str, float]:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h = gray.shape[0]
    top = float(gray[: max(1, int(h * 0.14))].mean())
    mid = float(gray[int(h * 0.25) : max(int(h * 0.25) + 1, int(h * 0.75))].mean())
    bot = float(gray[int(h * 0.88) :].mean())
    return {"top": round(top, 1), "center": round(mid, 1), "bottom": round(bot, 1)}


def _detect_visual_x_buttons(
    bgr: np.ndarray,
    win_w: float,
    win_h: float,
) -> list[dict[str, Any]]:
    """Detect circular/compact `×` close buttons visually using OpenCV.

    Scans upper-right header zone (ads/landing pages) and upper-right corners of
    bright modal cards (in-game / Douyin promo popups).
    """
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    sx = win_w / float(max(w, 1))
    sy = win_h / float(max(h, 1))

    candidates: list[dict[str, Any]] = []

    def _has_x_shape(patch: np.ndarray) -> float:
        """Return a rough score [0..1] for how much `patch` looks like an `×` icon."""
        if patch.size == 0 or min(patch.shape[:2]) < 14:
            return 0.0
        norm = cv2.resize(patch, (48, 48), interpolation=cv2.INTER_AREA)
        # Ensure foreground glyph stands out from background (works for dark-on-light and light-on-dark)
        edges = cv2.Canny(norm, 60, 160)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=10, minLineLength=10, maxLineGap=6)
        if lines is None:
            return 0.0
        pos_diag = 0
        neg_diag = 0
        for ln in lines.reshape(-1, 4):
            x1, y1, x2, y2 = int(ln[0]), int(ln[1]), int(ln[2]), int(ln[3])
            dx, dy = x2 - x1, y2 - y1
            if abs(dx) < 3 or abs(dy) < 3:
                continue
            ang = abs(np.degrees(np.arctan2(dy, dx)))
            # Keep lines near ±45° (25°..65° or 115°..155°)
            if 25 <= ang <= 65:
                if dx * dy > 0:
                    pos_diag += 1
                else:
                    neg_diag += 1
        if pos_diag >= 1 and neg_diag >= 1:
            return min(0.95, 0.55 + 0.1 * min(pos_diag + neg_diag, 4))
        return 0.0

    # 1. Detect circular close badges in the upper-right / right half (y: 4%..65%, x: 68%..99%)
    y1, y2 = int(h * 0.04), int(h * 0.65)
    x1, x2 = int(w * 0.68), int(w * 0.99)
    roi = gray[y1:y2, x1:x2]
    blur = cv2.GaussianBlur(roi, (5, 5), 1.2)
    min_r = max(10, int(w * 0.024))
    max_r = max(min_r + 6, int(w * 0.058))
    circles = cv2.HoughCircles(
        blur,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=int(w * 0.08),
        param1=90,
        param2=24,
        minRadius=min_r,
        maxRadius=max_r,
    )
    if circles is not None:
        for c in circles.reshape(-1, 3):
            cx_r, cy_r, r = float(c[0]), float(c[1]), float(c[2])
            px, py = x1 + cx_r, y1 + cy_r
            pad = int(r * 0.72)
            p_y1, p_y2 = max(0, int(py - pad)), min(h, int(py + pad))
            p_x1, p_x2 = max(0, int(px - pad)), min(w, int(px + pad))
            x_score = _has_x_shape(gray[p_y1:p_y2, p_x1:p_x2])
            if x_score >= 0.55:
                candidates.append(
                    {
                        "source": "visual_circle_x",
                        "label": "×",
                        "x": round(px * sx, 1),
                        "y": round(py * sy, 1),
                        "conf": round(x_score, 3),
                        "radius_pt": round(r * sx, 1),
                    }
                )

    # 2. Also detect bright centered modal popup cards and check their top-right corner
    _, bright_mask = cv2.threshold(gray, 215, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(bright_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours:
        bx, by, bw, bh = cv2.boundingRect(cnt)
        # Modal card is usually 55%-92% screen width and 22%-75% screen height
        if not (0.52 * w <= bw <= 0.94 * w and 0.18 * h <= bh <= 0.78 * h):
            continue
        # Check top-right corner of the card for an `×` glyph
        c_size = int(min(bw, bh) * 0.16)
        cy1, cy2 = max(0, by), min(h, by + c_size)
        cx1, cx2 = max(0, bx + bw - c_size), min(w, bx + bw)
        patch = gray[cy1:cy2, cx1:cx2]
        x_score = _has_x_shape(patch)
        if x_score >= 0.55:
            px, py = (cx1 + cx2) / 2.0, (cy1 + cy2) / 2.0
            candidates.append(
                {
                    "source": "visual_modal_x",
                    "label": "×",
                    "x": round(px * sx, 1),
                    "y": round(py * sy, 1),
                    "conf": round(min(0.92, x_score + 0.05), 3),
                }
            )

    # Deduplicate nearby candidates (< 22 pt apart), keeping highest conf
    source_rank = {"ocr_exact": 4, "ocr_text": 3, "visual_modal_x": 2, "visual_circle_x": 1}
    candidates.sort(key=lambda c: (-source_rank.get(c["source"], 0), -c["conf"], c["y"]))
    deduped: list[dict[str, Any]] = []
    for c in candidates:
        if any(((c["x"] - d["x"]) ** 2 + (c["y"] - d["y"]) ** 2) ** 0.5 < 22.0 for d in deduped):
            continue
        deduped.append(c)
    return deduped


def find_close_buttons(
    image: bytes | np.ndarray | Image.Image | None = None,
    path: str | Path | None = None,
    *,
    platform: str = "ios",
    texts: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Find candidate close/dismiss buttons (`×`, `关闭`, `跳过`, `取消`, etc.) in **points**.

    Combines local OCR text matching with OpenCV visual `×` detection.
    """
    bgr, win_w, win_h = _load_image_bgr(image=image, path=path, platform=platform)
    ocr_rows = texts if texts is not None else screen_texts(image=bgr, platform=platform, win_size=(win_w, win_h))

    candidates: list[dict[str, Any]] = []
    for r in ocr_rows:
        txt = r["text"].strip()
        if txt in _TEXT_CLOSE_EXACT:
            candidates.append(
                {
                    "source": "ocr_exact",
                    "label": txt,
                    "x": r["x"],
                    "y": r["y"],
                    "conf": round(min(0.98, r["conf"] + 0.1), 3),
                }
            )
        elif len(txt) <= 8 and any(k in txt for k in _TEXT_CLOSE_CONTAINS):
            candidates.append(
                {
                    "source": "ocr_text",
                    "label": txt,
                    "x": r["x"],
                    "y": r["y"],
                    "conf": round(r["conf"], 3),
                }
            )

    candidates.extend(_detect_visual_x_buttons(bgr, win_w, win_h))

    # Prioritize explicit text close buttons and modal card corner × over generic circles (e.g. game fans).
    source_rank = {"ocr_exact": 4, "ocr_text": 3, "visual_modal_x": 2, "visual_circle_x": 1}
    candidates.sort(key=lambda c: (-source_rank.get(c["source"], 0), -c["conf"], c["y"]))
    deduped: list[dict[str, Any]] = []
    for c in candidates:
        if any(((c["x"] - d["x"]) ** 2 + (c["y"] - d["y"]) ** 2) ** 0.5 < 22.0 for d in deduped):
            continue
        deduped.append(c)
    return deduped


def classify_screen(
    image: bytes | np.ndarray | Image.Image | None = None,
    path: str | Path | None = None,
    *,
    platform: str = "ios",
    texts: list[dict[str, Any]] | None = None,
    include_texts: bool = False,
) -> dict[str, Any]:
    """Classify which UI layer is currently on top (game/app vs ad vs landing page vs popup).

    Solves the blind spot where `current_app()` only reports the host app bundle id
    (e.g. `com.ss.iphone.ugc.Aweme` for Douyin feed, mini-game, ad video, AND landing page).
    """
    bgr, win_w, win_h = _load_image_bgr(image=image, path=path, platform=platform)
    ocr_rows = texts if texts is not None else screen_texts(image=bgr, platform=platform, win_size=(win_w, win_h))
    joined = " | ".join(r["text"] for r in ocr_rows)
    joined_low = joined.lower()
    lum = _strip_luminance(bgr)

    def _hits(keys: tuple[str, ...]) -> list[str]:
        return [k for k in keys if k.lower() in joined_low]

    confirm_hits = _hits(_AD_CONFIRM_KEYS)
    done_hits = _hits(_AD_REWARD_DONE_KEYS)
    ad_hits = _hits(_AD_VIDEO_KEYS)
    landing_hits = _hits(_LANDING_PAGE_KEYS)
    popup_hits = _hits(_POPUP_DIALOG_KEYS)

    # Extract countdown seconds if visible
    countdown_sec: int | None = None
    for r in ocr_rows:
        m = _COUNTDOWN_RE.search(r["text"])
        if m and any(k in r["text"] for k in ("秒", "倒计时", "再看", "跳过", "可领")):
            val = int(m.group(1))
            if 0 < val <= 120:
                countdown_sec = val
                break

    if confirm_hits:
        layer = "ad_confirm"
        signals = confirm_hits
    elif done_hits:
        layer = "ad_reward_done"
        signals = done_hits
    elif landing_hits:
        layer = "landing_page"
        signals = landing_hits
    elif ad_hits or (lum["bottom"] >= 85 and countdown_sec is not None):
        layer = "ad_video"
        signals = ad_hits or [f"countdown={countdown_sec}s"]
    elif popup_hits:
        layer = "popup_dialog"
        signals = popup_hits
    else:
        layer = "game_or_app"
        signals = []

    close_candidates = find_close_buttons(image=bgr, platform=platform, texts=ocr_rows)
    is_ad = layer in ("ad_video", "ad_confirm", "ad_reward_done", "landing_page")
    has_popup = is_ad or layer == "popup_dialog"

    out: dict[str, Any] = {
        "layer": layer,
        "is_ad": is_ad,
        "has_popup": has_popup,
        "safe_to_tap_content": not has_popup,
        "countdown_sec": countdown_sec,
        "signals": signals,
        "luminance": lum,
        "text_count": len(ocr_rows),
        "close_candidates": close_candidates[:5],
    }
    if include_texts:
        out["texts"] = ocr_rows
    return out


def close_topmost(
    *,
    platform: str = "ios",
    dry_run: bool = False,
    verify: bool = True,
) -> dict[str, Any]:
    """Detect and tap the topmost close/dismiss button (`×`, `关闭`, `跳过`, `取消`, etc.).

    Combines WDA/Android accessibility text hits (when fast & available) with
    local OCR + OpenCV visual `×` detection.
    """
    info = classify_screen(platform=platform)
    cands = info["close_candidates"]
    if not cands:
        return {
            "ok": False,
            "reason": "no_close_button_found",
            "layer": info["layer"],
            "signals": info["signals"],
        }

    target = cands[0]
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "layer": info["layer"],
            "target": target,
            "all_candidates": cands,
        }

    if platform == "android":
        import sys

        android_dir = str(Path(__file__).resolve().parents[2] / "android")
        if android_dir not in sys.path:
            sys.path.insert(0, android_dir)
        import android_helpers as ah  # type: ignore

        ah.tap(target["x"], target["y"])
    else:
        from . import helpers

        helpers.tap(target["x"], target["y"])

    result: dict[str, Any] = {
        "ok": True,
        "layer_before": info["layer"],
        "tapped": target,
    }
    if verify:
        time.sleep(0.6)
        after = classify_screen(platform=platform)
        result["layer_after"] = after["layer"]
        result["closed"] = (
            after["layer"] != info["layer"]
            or not after["has_popup"]
            or after["text_count"] != info["text_count"]
        )
    return result


def close_stack(
    *,
    platform: str = "ios",
    max_layers: int = 4,
) -> dict[str, Any]:
    """Repeatedly dismiss stacked popups/ads/landing pages until `game_or_app` is visible."""
    history: list[dict[str, Any]] = []
    for _ in range(max_layers):
        info = classify_screen(platform=platform)
        if not info["has_popup"]:
            return {"ok": True, "layer": info["layer"], "closed_layers": len(history), "steps": history}
        res = close_topmost(platform=platform, verify=True)
        history.append(res)
        if not res.get("ok") or not res.get("closed"):
            return {"ok": False, "layer": info["layer"], "closed_layers": len(history), "steps": history}
    final = classify_screen(platform=platform)
    return {"ok": not final["has_popup"], "layer": final["layer"], "closed_layers": len(history), "steps": history}
