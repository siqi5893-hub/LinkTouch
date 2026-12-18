"""iPhone 自动刷短视频脚本（基于 灵触 LinkTouch / WDA，仅执行自然上滑切视频）。

用法：
  py <安装目录>\scripts\iphone_auto_swipe.py
  py <安装目录>\scripts\iphone_auto_swipe.py --min 5 --max 12 --count 50
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from phone_harness import helpers  # noqa: E402


def swipe_next(width: float, height: float) -> None:
    """从屏幕中下部自然上滑到中上部，切换到下一个视频。"""
    x1 = width * random.uniform(0.42, 0.58)
    y1 = height * random.uniform(0.74, 0.82)
    x2 = x1 + random.uniform(-width * 0.04, width * 0.04)
    y2 = height * random.uniform(0.20, 0.28)
    duration = random.uniform(0.22, 0.38)
    helpers.retry(lambda: helpers.swipe(x1, y1, x2, y2, seconds=duration), attempts=3)


def main() -> None:
    parser = argparse.ArgumentParser(description="iPhone 自动刷短视频（纯上滑切视频）")
    parser.add_argument("--min", dest="min_sec", type=float, default=6.0, help="单条最少停留秒数（默认 6）")
    parser.add_argument("--max", dest="max_sec", type=float, default=14.0, help="单条最多停留秒数（默认 14）")
    parser.add_argument("--count", type=int, default=0, help="总滑动次数，0 表示一直刷直到 Ctrl+C（默认 0）")
    parser.add_argument("--app", type=str, default="", help="可选：启动前自动打开的 App 名（如 抖音、小红书、快手、B站）")
    args = parser.parse_args()

    if args.min_sec <= 0 or args.max_sec < args.min_sec:
        print("[FAIL] 停留时间参数无效，请确保 0 < min <= max。")
        sys.exit(1)

    if args.app:
        print(f"正在打开应用：{args.app} ...")
        helpers.open_app(args.app)
        helpers.wait_stable()

    info = helpers.screen_info()
    w, h = float(info["width"]), float(info["height"])
    print("============================================")
    print("        iPhone 自动刷视频已启动")
    print("============================================")
    print(f"  屏幕尺寸：{int(w)} x {int(h)} ({info.get('units', 'points')})")
    print(f"  停留区间：{args.min_sec:.1f} ~ {args.max_sec:.1f} 秒")
    print(f"  目标次数：{'无限（按 Ctrl+C 随时停止）' if args.count == 0 else args.count}")
    print("============================================\n")

    done = 0
    try:
        while args.count == 0 or done < args.count:
            wait_s = random.uniform(args.min_sec, args.max_sec)
            print(f"[第 {done + 1} 条] 观看 {wait_s:.1f} 秒后上滑...", flush=True)
            time.sleep(wait_s)
            swipe_next(w, h)
            done += 1
    except KeyboardInterrupt:
        print(f"\n已手动停止，本次共滑动 {done} 次。")
        return

    print(f"\n已完成全部 {done} 次滑动。")


if __name__ == "__main__":
    main()
