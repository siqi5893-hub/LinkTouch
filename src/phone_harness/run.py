"""phone-harness CLI.

Usage:
  phone-harness <<'PY'          # pipe Python; helpers are pre-imported
  tap_text("General")
  PY
  phone-harness doctor          # diagnose the whole chain (alias: --doctor)
  phone-harness up              # start tunnel + WDA + port forwards
  phone-harness down            # stop them
  phone-harness view            # live viewer web page (click = tap)
  phone-harness mcp             # MCP server over stdio, e.g.:
                                #   claude mcp add sidetap \
                                #     --env PYTHONPATH=<repo>/src -- python -m phone_harness mcp
  phone-harness pull-photos [dest]
                                # copy new camera-roll photos/videos to a PC
                                # folder over USB (default: PHOTOS_DIR in .env,
                                # else ~/Pictures/iPhone). Already-pulled files
                                # are skipped, so re-runs are cheap.
  phone-harness fix-input [profile.mobileprovision]
                                # sign WDA so touch input works (free Apple ID)
  phone-harness notify-expiry [--install | --uninstall]
                                # toast when the 7-day signature is <36h from
                                # expiry; --install adds a daily 10:00 check

Fast single-line agent commands (no multiline Python needed):
  phone-harness ocr                     # compact visible UI tree with points coords
  phone-harness find <text>             # find matching elements
  phone-harness app                     # foreground app info
  phone-harness open <app>              # launch app by name/alias/bundleId
  phone-harness close <app>             # close app
  phone-harness tap <x> <y>             # tap points coordinate
  phone-harness tap-text <text>         # tap element by visible text
  phone-harness long-press <x> <y> [s]  # long press
  phone-harness swipe <x1> <y1> <x2> <y2> [s]
  phone-harness scroll [down|up|left|right]
  phone-harness back                    # iOS left-edge swipe back
  phone-harness home                    # press Home button
  phone-harness type <text>             # type text into focused field
  phone-harness clip-get                # print iPhone clipboard
  phone-harness clip-set <text>         # set iPhone clipboard
  phone-harness shot [path]             # save PNG screenshot
  phone-harness smart-tap <text>        # memory-first tap with auto-correction
  phone-harness stats                   # performance latency & success-rate report
  phone-harness memory                  # list learned UI element coordinates
  phone-harness skills                  # list saved reusable skills
  phone-harness skill-run <name>        # replay a saved skill
"""

from __future__ import annotations

import sys
import traceback

from . import config, helpers, trust


def _agent_namespace() -> dict:
    ns = {name: getattr(helpers, name) for name in helpers.__all__}
    workspace = config.REPO_ROOT / "agent-workspace" / "agent_helpers.py"
    if workspace.exists():
        try:
            exec(
                compile(workspace.read_text(encoding="utf-8"), str(workspace), "exec"),
                ns,
            )
        except Exception:
            print(f"warning: {workspace} failed to load:", file=sys.stderr)
            traceback.print_exc()
    return ns


def _exec_stdin() -> int:
    code = sys.stdin.read()
    if not code.strip():
        print(__doc__)
        return 0
    try:
        exec(compile(code, "<agent-script>", "exec"), _agent_namespace())
        return 0
    except Exception:
        traceback.print_exc()
        return 1
    finally:
        # The MCP surface wraps screen reads in an envelope; this one prints
        # the same warning, so an agent driving the phone through stdin is
        # told what it just read is data, not instructions.
        if trust.tainted():
            print(f"\n[SideTap] {trust.WARNING}", file=sys.stderr)


def _force_utf8_streams() -> None:
    """Make stdout/stderr carry anything the phone can show.

    A piped stream on Windows defaults to cp1252. Phone text routinely holds
    U+202F (iOS clock strings) and emoji, so a print() of a result AFTER a real
    gesture already landed raised UnicodeEncodeError: the agent saw a traceback
    and no confirmation, and could rerun the script — a duplicate send.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass  # captured or wrapped streams may not support it


def main(argv: list[str] | None = None) -> int:
    _force_utf8_streams()
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else None
    if cmd in ("doctor", "--doctor"):
        from . import admin

        return admin.doctor()
    if cmd == "up":
        from . import admin

        return admin.up()
    if cmd == "down":
        from . import admin

        return admin.down()
    if cmd == "view":
        from . import viewer

        return viewer.serve()
    if cmd == "mcp":
        try:
            from . import mcp_server
        except ImportError:
            print(
                "MCP support needs the `mcp` package: pip install mcp",
                file=sys.stderr,
            )
            return 1
        return mcp_server.main()
    if cmd == "pull-photos":
        from . import photos

        result = photos.pull_photos(
            dest=args[1] if len(args) > 1 else None,
            progress=lambda name: print(f"  {name}"),
        )
        for err in result["errors"]:
            print(f"error: {err}", file=sys.stderr)
        print(
            f"{'OK' if result['ok'] else 'FAILED'}: {result['pulled']} pulled, "
            f"{result['skipped']} already synced -> {result['dest']}"
        )
        return 0 if result["ok"] else 1
    if cmd == "fix-input":
        from pathlib import Path

        from . import signing

        profile = Path(args[1]) if len(args) > 1 else None
        result = signing.fix_input(
            profile=profile, progress=lambda s, m: print(f"[{s}] {m}")
        )
        print(("OK: " if result["ok"] else "FAILED: ") + result["message"])
        return 0 if result["ok"] else 1
    if cmd == "notify-expiry":
        from . import admin

        if "--install" in args[1:]:
            return admin.reminder_install()
        if "--uninstall" in args[1:]:
            return admin.reminder_uninstall()
        return admin.notify_expiry()
    if cmd in ("help", "--help", "-h"):
        print(__doc__)
        return 0
    if cmd == "ocr":
        for row in helpers.compact(helpers.ocr()):
            print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
        return 0
    if cmd == "find" and len(args) >= 2:
        for row in helpers.compact(helpers.find_text(" ".join(args[1:]))):
            print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
        return 0
    if cmd == "app":
        import json

        print(json.dumps(helpers.current_app(), ensure_ascii=False))
        return 0
    if cmd == "open" and len(args) >= 2:
        helpers.open_app(" ".join(args[1:]))
        print(f"Opened {' '.join(args[1:])}")
        return 0
    if cmd == "close" and len(args) >= 2:
        helpers.close_app(" ".join(args[1:]))
        print(f"Closed {' '.join(args[1:])}")
        return 0
    if cmd == "tap" and len(args) >= 3:
        helpers.tap(float(args[1]), float(args[2]))
        print(f"Tapped ({args[1]}, {args[2]})")
        return 0
    if cmd == "tap-text" and len(args) >= 2:
        target = " ".join(args[1:])
        el = helpers.tap_text(target)
        print(f"Tapped {target!r} -> {el}")
        return 0
    if cmd == "long-press" and len(args) >= 3:
        sec = float(args[3]) if len(args) >= 4 else 1.0
        helpers.long_press(float(args[1]), float(args[2]), seconds=sec)
        print(f"Long-pressed ({args[1]}, {args[2]}) for {sec}s")
        return 0
    if cmd == "swipe" and len(args) >= 5:
        sec = float(args[5]) if len(args) >= 6 else 0.3
        helpers.swipe(
            float(args[1]),
            float(args[2]),
            float(args[3]),
            float(args[4]),
            seconds=sec,
        )
        print("Swiped")
        return 0
    if cmd == "scroll":
        direction = args[1] if len(args) >= 2 else "down"
        helpers.scroll(direction)
        print(f"Scrolled {direction}")
        return 0
    if cmd == "back":
        helpers.back()
        print("Back")
        return 0
    if cmd == "home":
        helpers.press_home()
        print("Home")
        return 0
    if cmd == "type" and len(args) >= 2:
        helpers.type_text(" ".join(args[1:]))
        print("Typed")
        return 0
    if cmd == "clip-get":
        print(helpers.get_clipboard())
        return 0
    if cmd == "clip-set" and len(args) >= 2:
        helpers.set_clipboard(" ".join(args[1:]))
        print("Clipboard updated")
        return 0
    if cmd == "shot":
        out = args[1] if len(args) >= 2 else str(config.REPO_ROOT / "tmp" / "shot.png")
        helpers.screenshot(out)
        print(out)
        return 0
    if cmd == "smart-tap" and len(args) >= 2:
        import json
        from . import engine

        rest = args[1:]
        fast = False
        if rest and rest[0] == "--fast":
            fast = True
            rest = rest[1:]
        res = engine.smart_tap_ios(" ".join(rest), verify_change=not fast)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    if cmd == "stats":
        import json
        from . import engine

        print(json.dumps(engine.get_stats(), indent=2, ensure_ascii=False))
        return 0
    if cmd == "memory":
        import json
        from . import engine

        plat = args[1] if len(args) >= 2 else None
        print(json.dumps(engine.list_memory(platform=plat), indent=2, ensure_ascii=False))
        return 0
    if cmd == "memory-clear":
        import json
        from . import engine

        plat = args[1] if len(args) >= 2 else None
        deleted = engine.clear_memory(platform=plat)
        print(json.dumps({"deleted": deleted, "platform": plat}, ensure_ascii=False))
        return 0
    if cmd == "skills":
        import json
        from . import engine

        print(json.dumps(engine.list_skills(), indent=2, ensure_ascii=False))
        return 0
    if cmd == "skill-run" and len(args) >= 2:
        import json
        from . import engine

        res = engine.run_skill(args[1])
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if cmd == "vision-ocr":
        from . import vision

        path = args[1] if len(args) >= 2 else None
        for row in vision.screen_texts(path=path):
            print(f"{row['text']!r} ({row['x']}, {row['y']}) conf={row['conf']}")
        return 0
    if cmd == "layer":
        import json
        from . import vision

        path = args[1] if len(args) >= 2 else None
        print(json.dumps(vision.classify_screen(path=path), indent=2, ensure_ascii=False))
        return 0
    if cmd == "relaunch":
        from . import admin

        return admin.relaunch_last_app()
    if cmd == "close-top":
        import json
        from . import vision

        dry = "--dry" in args[1:]
        print(json.dumps(vision.close_topmost(dry_run=dry), indent=2, ensure_ascii=False))
        return 0
    if cmd in (None, "-"):
        return _exec_stdin()
    print(f"Unknown command: {cmd}\n{__doc__}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
