"""LinkTouch Intelligence Engine (SQLite + JSON, zero external dependencies).

Provides four modular capabilities for both iOS and Android:
  1. Operation Memory  : remembers (platform, app_id, target_text) -> (x, y, type, hits)
  2. Auto-Correction   : smart_tap() uses memory first (skipping full UI-tree dump),
                         verifies screen change, and auto-re-locates + updates memory on drift
  3. Skill Learning    : records recent successful actions and saves/replays parameterized flows
  4. Performance Stats : tracks latency (ms), success rate, and top failure reasons per tool/app
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable

from . import config

_DB_LOCK = threading.Lock()
_RECENT_ACTIONS: deque[dict[str, Any]] = deque(maxlen=40)


def _db_path() -> Path:
    p = config.STATE_DIR / "engine.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _skills_dir() -> Path:
    d = config.STATE_DIR / "skills"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_engine() -> None:
    with _DB_LOCK, _conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS element_memory (
                platform TEXT NOT NULL,
                app_id TEXT NOT NULL,
                target_text TEXT NOT NULL,
                x REAL NOT NULL,
                y REAL NOT NULL,
                elem_type TEXT DEFAULT '',
                hit_count INTEGER DEFAULT 1,
                heal_count INTEGER DEFAULT 0,
                updated_at REAL NOT NULL,
                PRIMARY KEY (platform, app_id, target_text)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS perf_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                platform TEXT NOT NULL,
                tool TEXT NOT NULL,
                app_id TEXT DEFAULT '',
                elapsed_ms REAL NOT NULL,
                ok INTEGER NOT NULL,
                error TEXT DEFAULT ''
            )
            """
        )
        conn.commit()


init_engine()


# ---- 1. Operation Memory ---------------------------------------------------


def remember_element(
    platform: str,
    app_id: str,
    target_text: str,
    x: float,
    y: float,
    elem_type: str = "",
    healed: bool = False,
) -> None:
    key_text = target_text.strip().lower()
    if not key_text:
        return
    now = time.time()
    with _DB_LOCK, _conn() as conn:
        row = conn.execute(
            "SELECT hit_count, heal_count FROM element_memory WHERE platform=? AND app_id=? AND target_text=?",
            (platform, app_id or "unknown", key_text),
        ).fetchone()
        if row:
            conn.execute(
                """
                UPDATE element_memory
                SET x=?, y=?, elem_type=?, hit_count=?, heal_count=?, updated_at=?
                WHERE platform=? AND app_id=? AND target_text=?
                """,
                (
                    float(x),
                    float(y),
                    elem_type,
                    int(row["hit_count"]) + 1,
                    int(row["heal_count"]) + (1 if healed else 0),
                    now,
                    platform,
                    app_id or "unknown",
                    key_text,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO element_memory
                (platform, app_id, target_text, x, y, elem_type, hit_count, heal_count, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    platform,
                    app_id or "unknown",
                    key_text,
                    float(x),
                    float(y),
                    elem_type,
                    1 if healed else 0,
                    now,
                ),
            )
        conn.commit()


def recall_element(platform: str, app_id: str, target_text: str) -> dict[str, Any] | None:
    key_text = target_text.strip().lower()
    with _DB_LOCK, _conn() as conn:
        row = conn.execute(
            "SELECT * FROM element_memory WHERE platform=? AND app_id=? AND target_text=?",
            (platform, app_id or "unknown", key_text),
        ).fetchone()
    return dict(row) if row else None


def list_memory(platform: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
    with _DB_LOCK, _conn() as conn:
        if platform:
            rows = conn.execute(
                "SELECT * FROM element_memory WHERE platform=? ORDER BY updated_at DESC LIMIT ?",
                (platform, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM element_memory ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


# ---- 2. Performance Stats & Action Recording -------------------------------


def record_perf(
    platform: str,
    tool: str,
    elapsed_ms: float,
    ok: bool,
    app_id: str = "",
    error: str = "",
    args: dict[str, Any] | None = None,
) -> None:
    with _DB_LOCK, _conn() as conn:
        conn.execute(
            "INSERT INTO perf_stats (ts, platform, tool, app_id, elapsed_ms, ok, error) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (time.time(), platform, tool, app_id or "", float(elapsed_ms), 1 if ok else 0, (error or "")[:240]),
        )
        conn.commit()
    if ok and tool not in {"stats", "list_skills", "save_skill", "list_memory"}:
        _RECENT_ACTIONS.append(
            {
                "platform": platform,
                "tool": tool,
                "args": args or {},
                "ts": time.time(),
            }
        )


def measure(platform: str, tool: str, fn: Callable[[], Any], app_id: str = "", args: dict[str, Any] | None = None) -> Any:
    t0 = time.perf_counter()
    try:
        res = fn()
        record_perf(platform, tool, (time.perf_counter() - t0) * 1000.0, True, app_id=app_id, args=args)
        return res
    except Exception as exc:
        record_perf(
            platform,
            tool,
            (time.perf_counter() - t0) * 1000.0,
            False,
            app_id=app_id,
            error=str(exc),
            args=args,
        )
        raise


def get_stats(limit_tools: int = 15) -> dict[str, Any]:
    with _DB_LOCK, _conn() as conn:
        total = conn.execute(
            "SELECT COUNT(*) AS n, SUM(ok) AS ok_n, AVG(elapsed_ms) AS avg_ms FROM perf_stats"
        ).fetchone()
        by_tool = conn.execute(
            """
            SELECT platform, tool,
                   COUNT(*) AS calls,
                   ROUND(100.0 * SUM(ok) / COUNT(*), 1) AS success_rate,
                   ROUND(AVG(elapsed_ms), 1) AS avg_ms,
                   ROUND(MAX(elapsed_ms), 1) AS max_ms
            FROM perf_stats
            GROUP BY platform, tool
            ORDER BY calls DESC, avg_ms DESC
            LIMIT ?
            """,
            (limit_tools,),
        ).fetchall()
        top_errors = conn.execute(
            """
            SELECT platform, tool, error, COUNT(*) AS cnt
            FROM perf_stats
            WHERE ok = 0 AND error != ''
            GROUP BY platform, tool, error
            ORDER BY cnt DESC
            LIMIT 8
            """
        ).fetchall()
        mem_cnt = conn.execute("SELECT COUNT(*) AS c, SUM(heal_count) AS h FROM element_memory").fetchone()

    n = int(total["n"] or 0)
    ok_n = int(total["ok_n"] or 0)
    return {
        "total_calls": n,
        "success_rate": round(100.0 * ok_n / n, 1) if n else 100.0,
        "avg_ms": round(float(total["avg_ms"] or 0.0), 1),
        "memory_entries": int(mem_cnt["c"] or 0),
        "auto_heals": int(mem_cnt["h"] or 0),
        "by_tool": [dict(r) for r in by_tool],
        "top_errors": [dict(r) for r in top_errors],
    }


# ---- 3. Smart Tap with Memory + Auto-Correction ----------------------------


def smart_tap_ios(target_text: str, verify_change: bool = True) -> dict[str, Any]:
    """Tap `target_text` on iPhone using Operation Memory first; auto-heal on UI drift."""
    from . import helpers

    t0 = time.perf_counter()
    try:
        app_id = (helpers.current_app() or {}).get("bundleId") or "unknown"
    except Exception:
        app_id = "unknown"

    mem = recall_element("ios", app_id, target_text)
    if mem:
        before_sig = None
        if verify_change:
            try:
                before_sig = [(r["text"], r["x"], r["y"]) for r in helpers.compact(helpers.ocr())[:12]]
            except Exception:
                before_sig = None
        helpers.tap(mem["x"], mem["y"])
        if not verify_change:
            remember_element("ios", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {"mode": "memory_fast", "app_id": app_id, "x": mem["x"], "y": mem["y"], "elapsed_ms": round(ms, 1)}

        time.sleep(0.45)
        try:
            after_rows = helpers.compact(helpers.ocr())
            after_sig = [(r["text"], r["x"], r["y"]) for r in after_rows[:12]]
        except Exception:
            after_rows, after_sig = [], None

        if before_sig is None or after_sig != before_sig:
            remember_element("ios", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {"mode": "memory_hit", "app_id": app_id, "x": mem["x"], "y": mem["y"], "elapsed_ms": round(ms, 1)}

        # Screen didn't change -> UI likely drifted; auto-correct from fresh UI tree
        hits = [r for r in after_rows if target_text.lower() in r["text"].lower()]
        if hits:
            el = hits[0]
            helpers.tap(el["x"], el["y"])
            remember_element("ios", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=True)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {"mode": "auto_healed", "app_id": app_id, "x": el["x"], "y": el["y"], "elapsed_ms": round(ms, 1)}

    # Cold start / memory miss: locate via UI tree and learn
    try:
        el = helpers.tap_text(target_text)
        remember_element("ios", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=bool(mem))
        ms = (time.perf_counter() - t0) * 1000.0
        record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
        return {"mode": "learned", "app_id": app_id, "x": el["x"], "y": el["y"], "elapsed_ms": round(ms, 1)}
    except Exception as exc:
        record_perf("ios", "smart_tap", (time.perf_counter() - t0) * 1000.0, False, app_id=app_id, error=str(exc))
        raise


def smart_tap_android(target_text: str, verify_change: bool = True) -> dict[str, Any]:
    """Tap `target_text` on Android using Operation Memory first; auto-heal on UI drift."""
    import sys

    android_dir = str(config.REPO_ROOT / "android")
    if android_dir not in sys.path:
        sys.path.insert(0, android_dir)
    import android_helpers as ah  # type: ignore

    t0 = time.perf_counter()
    try:
        app_id = (ah.current_app() or {}).get("package") or "unknown"
    except Exception:
        app_id = "unknown"

    mem = recall_element("android", app_id, target_text)
    if mem:
        before_sig = None
        if verify_change:
            try:
                before_sig = [(r["text"], r["x"], r["y"]) for r in ah.compact(ah.ocr())[:12]]
            except Exception:
                before_sig = None
        ah.tap(mem["x"], mem["y"])
        if not verify_change:
            remember_element("android", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {"mode": "memory_fast", "app_id": app_id, "x": mem["x"], "y": mem["y"], "elapsed_ms": round(ms, 1)}

        time.sleep(0.45)
        try:
            after_rows = ah.compact(ah.ocr())
            after_sig = [(r["text"], r["x"], r["y"]) for r in after_rows[:12]]
        except Exception:
            after_rows, after_sig = [], None

        if before_sig is None or after_sig != before_sig:
            remember_element("android", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {"mode": "memory_hit", "app_id": app_id, "x": mem["x"], "y": mem["y"], "elapsed_ms": round(ms, 1)}

        hits = [r for r in after_rows if target_text.lower() in r["text"].lower()]
        if hits:
            el = hits[0]
            ah.tap(el["x"], el["y"])
            remember_element("android", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=True)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {"mode": "auto_healed", "app_id": app_id, "x": el["x"], "y": el["y"], "elapsed_ms": round(ms, 1)}

    try:
        el = ah.tap_text(target_text)
        remember_element("android", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=bool(mem))
        ms = (time.perf_counter() - t0) * 1000.0
        record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
        return {"mode": "learned", "app_id": app_id, "x": el["x"], "y": el["y"], "elapsed_ms": round(ms, 1)}
    except Exception as exc:
        record_perf("android", "android_smart_tap", (time.perf_counter() - t0) * 1000.0, False, app_id=app_id, error=str(exc))
        raise


# ---- 4. Skill Learning & Replay --------------------------------------------


def save_skill(name: str, steps: list[dict[str, Any]] | None = None, description: str = "") -> dict[str, Any]:
    """Save a sequence of steps (or recent successful actions if steps is omitted) as a reusable skill."""
    safe_name = "".join(c for c in name.strip() if c.isalnum() or c in ("-", "_", ".")).strip(".")
    if not safe_name:
        raise ValueError("Invalid skill name")
    chosen = steps if steps is not None else [
        {"tool": a["tool"], "args": a["args"]} for a in list(_RECENT_ACTIONS)[-10:]
    ]
    if not chosen:
        raise ValueError("No steps provided and no recent recorded actions available")
    payload = {
        "name": safe_name,
        "description": description or f"Reusable skill ({len(chosen)} steps)",
        "created_at": time.time(),
        "steps": chosen,
    }
    path = _skills_dir() / f"{safe_name}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "name": safe_name, "steps": len(chosen), "path": str(path)}


def list_skills() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in sorted(_skills_dir().glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            out.append(
                {
                    "name": data.get("name", f.stem),
                    "description": data.get("description", ""),
                    "steps": len(data.get("steps") or []),
                }
            )
        except Exception:
            continue
    return out


def _subst(val: Any, params: dict[str, Any]) -> Any:
    if isinstance(val, str):
        out = val
        for k, v in params.items():
            out = out.replace("{" + str(k) + "}", str(v))
        return out
    if isinstance(val, dict):
        return {k: _subst(v, params) for k, v in val.items()}
    if isinstance(val, list):
        return [_subst(x, params) for x in val]
    return val


def run_skill(name: str, params: dict[str, Any] | None = None, tool_map: dict[str, Callable] | None = None) -> list[dict[str, Any]]:
    """Replay a saved skill with optional `{param}` substitutions."""
    path = _skills_dir() / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Skill not found: {name}")
    data = json.loads(path.read_text(encoding="utf-8"))
    steps = data.get("steps") or []
    if tool_map is None:
        from . import mcp_server

        tool_map = mcp_server._ACT_TOOLS

    results: list[dict[str, Any]] = []
    p = params or {}
    for step in steps:
        tname = step.get("tool")
        targs = _subst(step.get("args") or {}, p)
        fn = tool_map.get(tname)
        if fn is None:
            results.append({"tool": tname, "ok": False, "error": f"unknown tool: {tname}"})
            break
        t0 = time.perf_counter()
        try:
            res = fn(**targs)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("skill", f"skill:{name}/{tname}", ms, True)
            results.append({"tool": tname, "ok": True, "elapsed_ms": round(ms, 1), "result": res})
        except Exception as exc:
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("skill", f"skill:{name}/{tname}", ms, False, error=str(exc))
            results.append({"tool": tname, "ok": False, "elapsed_ms": round(ms, 1), "error": str(exc)})
            break
    return results
