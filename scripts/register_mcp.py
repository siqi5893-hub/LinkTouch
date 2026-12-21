"""One-click MCP server registration for Codex CLI, Claude Code, and Cursor.

Registers the dual-platform (iOS + Android) LinkTouch MCP server so AI agents
call fast native UI-tree / touch tools directly instead of falling back to slow
desktop screenshot + mouse Computer Use.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = str(REPO_ROOT / "src")
PY_EXE = sys.executable


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def write_project_mcp_json() -> None:
    mcp_file = REPO_ROOT / ".mcp.json"
    cfg = {
        "mcpServers": {
            "linktouch": {
                "command": "py" if sys.platform == "win32" else "python3",
                "args": ["-m", "phone_harness", "mcp"],
                "env": {"PYTHONPATH": "./src"},
            }
        }
    }
    mcp_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Project .mcp.json written: {mcp_file}")


def register_codex() -> None:
    codex = shutil.which("codex")
    if not codex:
        print("[SKIP] Codex CLI not found on PATH.")
        return
    _run([codex, "mcp", "remove", "linktouch"])
    _run([codex, "mcp", "remove", "sidetap"])
    proc = _run(
        [
            codex,
            "mcp",
            "add",
            "linktouch",
            "--env",
            f"PYTHONPATH={SRC_DIR}",
            "--",
            PY_EXE,
            "-m",
            "phone_harness",
            "mcp",
        ]
    )
    if proc.returncode == 0:
        print(f"[OK] Registered 'linktouch' MCP in OpenAI Codex CLI ({PY_EXE})")
    else:
        print(f"[WARN] Codex MCP registration returned {proc.returncode}: {(proc.stderr or proc.stdout).strip()}")


def register_claude() -> None:
    claude = shutil.which("claude")
    if not claude:
        print("[SKIP] Claude Code CLI not found on PATH (project .mcp.json still works).")
        return
    _run([claude, "mcp", "remove", "-s", "user", "linktouch"])
    proc = _run(
        [
            claude,
            "mcp",
            "add",
            "-s",
            "user",
            "linktouch",
            "-e",
            f"PYTHONPATH={SRC_DIR}",
            "--",
            PY_EXE,
            "-m",
            "phone_harness",
            "mcp",
        ]
    )
    if proc.returncode == 0:
        print("[OK] Registered 'linktouch' MCP in Claude Code CLI (user scope)")
    else:
        print(f"[WARN] Claude MCP registration returned {proc.returncode}: {(proc.stderr or proc.stdout).strip()}")


def register_cursor() -> None:
    cursor_dir = Path.home() / ".cursor"
    if not cursor_dir.exists():
        print("[SKIP] ~/.cursor directory not found.")
        return
    cfg_path = cursor_dir / "mcp.json"
    data: dict = {}
    if cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    servers = data.setdefault("mcpServers", {})
    servers["linktouch"] = {
        "command": PY_EXE,
        "args": ["-m", "phone_harness", "mcp"],
        "env": {"PYTHONPATH": SRC_DIR},
    }
    cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] Registered 'linktouch' MCP in Cursor ({cfg_path})")


def main() -> int:
    print("==================================================")
    print("  LinkTouch MCP Registration (iOS + Android)")
    print("==================================================")
    write_project_mcp_json()
    register_codex()
    register_claude()
    register_cursor()
    print("\nDone! Restart your AI Agent session to load the native 'linktouch' MCP tools.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
