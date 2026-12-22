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
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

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


@contextmanager
def _conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(_db_path(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


DEFAULT_TTL_DAYS = 30.0


def init_engine() -> None:
    with _DB_LOCK, _conn() as conn:
        cols = {
            r[1]
            for r in conn.execute("PRAGMA table_info(element_memory)").fetchall()
        }
        if cols and "page_ctx" not in cols:
            conn.execute("ALTER TABLE element_memory RENAME TO _element_memory_old")
            conn.execute(
                """
                CREATE TABLE element_memory (
                    platform TEXT NOT NULL,
                    app_id TEXT NOT NULL,
                    page_ctx TEXT NOT NULL DEFAULT '',
                    target_text TEXT NOT NULL,
                    x REAL NOT NULL,
                    y REAL NOT NULL,
                    elem_type TEXT DEFAULT '',
                    hit_count INTEGER DEFAULT 1,
                    heal_count INTEGER DEFAULT 0,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (platform, app_id, page_ctx, target_text)
                )
                """
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO element_memory
                (platform, app_id, page_ctx, target_text, x, y, elem_type, hit_count, heal_count, updated_at)
                SELECT platform, app_id, '', target_text, x, y, elem_type, hit_count, heal_count, updated_at
                FROM _element_memory_old
                """
            )
            conn.execute("DROP TABLE _element_memory_old")
        else:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS element_memory (
                    platform TEXT NOT NULL,
                    app_id TEXT NOT NULL,
                    page_ctx TEXT NOT NULL DEFAULT '',
                    target_text TEXT NOT NULL,
                    x REAL NOT NULL,
                    y REAL NOT NULL,
                    elem_type TEXT DEFAULT '',
                    hit_count INTEGER DEFAULT 1,
                    heal_count INTEGER DEFAULT 0,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (platform, app_id, page_ctx, target_text)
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
    page_ctx: str = "",
) -> None:
    key_text = target_text.strip().lower()
    if not key_text:
        return
    app = (app_id or "unknown").strip() or "unknown"
    ctx = (page_ctx or "").strip()
    now = time.time()
    with _DB_LOCK, _conn() as conn:
        row = conn.execute(
            """
            SELECT hit_count, heal_count FROM element_memory
            WHERE platform=? AND app_id=? AND page_ctx=? AND target_text=?
            """,
            (platform, app, ctx, key_text),
        ).fetchone()
        if row:
            conn.execute(
                """
                UPDATE element_memory
                SET x=?, y=?, elem_type=?, hit_count=?, heal_count=?, updated_at=?
                WHERE platform=? AND app_id=? AND page_ctx=? AND target_text=?
                """,
                (
                    float(x),
                    float(y),
                    elem_type,
                    int(row["hit_count"]) + 1,
                    int(row["heal_count"]) + (1 if healed else 0),
                    now,
                    platform,
                    app,
                    ctx,
                    key_text,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO element_memory
                (platform, app_id, page_ctx, target_text, x, y, elem_type, hit_count, heal_count, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    platform,
                    app,
                    ctx,
                    key_text,
                    float(x),
                    float(y),
                    elem_type,
                    1 if healed else 0,
                    now,
                ),
            )
        conn.commit()


def recall_element(
    platform: str,
    app_id: str,
    target_text: str,
    page_ctx: str = "",
    max_age_days: float = DEFAULT_TTL_DAYS,
) -> dict[str, Any] | None:
    key_text = target_text.strip().lower()
    if not key_text:
        return None
    app = (app_id or "unknown").strip() or "unknown"
    ctx = (page_ctx or "").strip()
    cutoff = time.time() - max_age_days * 86400.0 if max_age_days and max_age_days > 0 else 0.0
    with _DB_LOCK, _conn() as conn:
        row = conn.execute(
            """
            SELECT * FROM element_memory
            WHERE platform=? AND app_id=? AND page_ctx=? AND target_text=? AND updated_at >= ?
            """,
            (platform, app, ctx, key_text, cutoff),
        ).fetchone()
        if row:
            out = dict(row)
            out["ctx_exact"] = True
            return out
        if ctx:
            row = conn.execute(
                """
                SELECT * FROM element_memory
                WHERE platform=? AND app_id=? AND target_text=? AND updated_at >= ?
                ORDER BY (page_ctx = '') DESC, hit_count DESC, updated_at DESC
                LIMIT 1
                """,
                (platform, app, key_text, cutoff),
            ).fetchone()
            if row:
                out = dict(row)
                out["ctx_exact"] = False
                return out
    return None


def list_memory(platform: str | None = None, app_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if platform:
        clauses.append("platform=?")
        params.append(platform)
    if app_id:
        clauses.append("app_id=?")
        params.append(app_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    with _DB_LOCK, _conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM element_memory {where} ORDER BY updated_at DESC LIMIT ?",
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def forget_element(
    platform: str,
    app_id: str,
    target_text: str,
    page_ctx: str | None = None,
) -> int:
    key_text = target_text.strip().lower()
    app = (app_id or "unknown").strip() or "unknown"
    with _DB_LOCK, _conn() as conn:
        if page_ctx is None:
            cur = conn.execute(
                "DELETE FROM element_memory WHERE platform=? AND app_id=? AND target_text=?",
                (platform, app, key_text),
            )
        else:
            cur = conn.execute(
                "DELETE FROM element_memory WHERE platform=? AND app_id=? AND page_ctx=? AND target_text=?",
                (platform, app, page_ctx.strip(), key_text),
            )
        conn.commit()
        return int(cur.rowcount or 0)


def clear_memory(
    platform: str | None = None,
    app_id: str | None = None,
    older_than_days: float | None = None,
) -> int:
    clauses: list[str] = []
    params: list[Any] = []
    if platform:
        clauses.append("platform=?")
        params.append(platform)
    if app_id:
        clauses.append("app_id=?")
        params.append(app_id)
    if older_than_days is not None:
        clauses.append("updated_at < ?")
        params.append(time.time() - float(older_than_days) * 86400.0)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with _DB_LOCK, _conn() as conn:
        cur = conn.execute(f"DELETE FROM element_memory {where}", params)
        conn.commit()
        return int(cur.rowcount or 0)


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


def _dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


def smart_tap_ios(target_text: str, verify_change: bool = True, page_ctx: str = "") -> dict[str, Any]:
    """Tap `target_text` on iPhone using Operation Memory first; auto-heal on UI drift.

    Optimized to avoid pre-tap OCR dumps:
      - `verify_change=False` -> 0 OCR calls (`memory_fast`)
      - `verify_change=True`  -> 0 OCR calls if foreground app changes, otherwise at most 1 post-tap OCR
    """
    from . import helpers

    t0 = time.perf_counter()
    try:
        app_id = (helpers.current_app() or {}).get("bundleId") or "unknown"
    except Exception:
        app_id = "unknown"

    mem = recall_element("ios", app_id, target_text, page_ctx=page_ctx)
    if mem:
        before_sig = None
        if verify_change:
            try:
                cached = helpers._cached_screen()
                if cached:
                    before_sig = [(r["text"], r["x"], r["y"]) for r in helpers.compact(cached)[:12]]
            except Exception:
                before_sig = None

        helpers.tap(mem["x"], mem["y"])
        if not verify_change:
            remember_element("ios", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False, page_ctx=page_ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "memory_fast",
                "app_id": app_id,
                "x": mem["x"],
                "y": mem["y"],
                "ocr_calls": 0,
                "elapsed_ms": round(ms, 1),
            }

        time.sleep(0.35)
        try:
            after_app = (helpers.current_app() or {}).get("bundleId") or "unknown"
        except Exception:
            after_app = app_id

        if after_app != app_id:
            remember_element("ios", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False, page_ctx=page_ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "memory_hit",
                "app_id": app_id,
                "x": mem["x"],
                "y": mem["y"],
                "ocr_calls": 0,
                "elapsed_ms": round(ms, 1),
            }

        try:
            after_rows = helpers.compact(helpers.ocr())
            after_sig = [(r["text"], r["x"], r["y"]) for r in after_rows[:12]]
        except Exception:
            after_rows, after_sig = [], None

        hits = [r for r in after_rows if target_text.lower() in r["text"].lower()]
        hits.sort(key=lambda r: (r["text"].lower().strip() != target_text.lower().strip(), len(r["text"])))
        if hits and _dist(hits[0]["x"], hits[0]["y"], mem["x"], mem["y"]) > 20.0:
            el = hits[0]
            helpers.tap(el["x"], el["y"])
            remember_element("ios", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=True, page_ctx=page_ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "auto_healed",
                "app_id": app_id,
                "x": el["x"],
                "y": el["y"],
                "ocr_calls": 1,
                "elapsed_ms": round(ms, 1),
            }

        if before_sig is None or after_sig != before_sig or not hits:
            remember_element("ios", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False, page_ctx=page_ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "memory_hit",
                "app_id": app_id,
                "x": mem["x"],
                "y": mem["y"],
                "ocr_calls": 1,
                "elapsed_ms": round(ms, 1),
            }

    # Cold start / memory miss: locate via UI tree and learn
    try:
        el = helpers.tap_text(target_text, remember=False)
        remember_element("ios", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=bool(mem), page_ctx=page_ctx)
        ms = (time.perf_counter() - t0) * 1000.0
        record_perf("ios", "smart_tap", ms, True, app_id=app_id, args={"text": target_text})
        return {
            "mode": "learned",
            "app_id": app_id,
            "x": el["x"],
            "y": el["y"],
            "ocr_calls": 1,
            "elapsed_ms": round(ms, 1),
        }
    except Exception as exc:
        record_perf("ios", "smart_tap", (time.perf_counter() - t0) * 1000.0, False, app_id=app_id, error=str(exc))
        raise


def smart_tap_android(target_text: str, verify_change: bool = True, page_ctx: str | None = None) -> dict[str, Any]:
    """Tap `target_text` on Android using Operation Memory first; auto-heal on UI drift.

    Uses foreground `(package, activity)` as context so same-label buttons on different pages
    do not overwrite each other. Avoids pre-tap OCR dumps for low-latency hits.
    """
    import sys

    android_dir = str(config.REPO_ROOT / "android")
    if android_dir not in sys.path:
        sys.path.insert(0, android_dir)
    import android_helpers as ah  # type: ignore

    t0 = time.perf_counter()
    try:
        cur = ah.current_app() or {}
        app_id = cur.get("package") or "unknown"
        ctx = (cur.get("activity") or "") if page_ctx is None else page_ctx
    except Exception:
        app_id, ctx = "unknown", (page_ctx or "")

    mem = recall_element("android", app_id, target_text, page_ctx=ctx)
    if mem:
        before_sig = None
        if verify_change:
            try:
                cached = ah.cached_screen() if hasattr(ah, "cached_screen") else None
                if cached:
                    before_sig = [(r["text"], r["x"], r["y"]) for r in ah.compact(cached)[:12]]
            except Exception:
                before_sig = None

        ah.tap(mem["x"], mem["y"])
        if not verify_change:
            remember_element("android", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False, page_ctx=ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "memory_fast",
                "app_id": app_id,
                "page_ctx": ctx,
                "x": mem["x"],
                "y": mem["y"],
                "ocr_calls": 0,
                "elapsed_ms": round(ms, 1),
            }

        time.sleep(0.35)
        try:
            after_cur = ah.current_app() or {}
            after_pkg = after_cur.get("package") or "unknown"
            after_act = after_cur.get("activity") or ""
        except Exception:
            after_pkg, after_act = app_id, ctx

        if (after_pkg, after_act) != (app_id, ctx):
            remember_element("android", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False, page_ctx=ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "memory_hit",
                "app_id": app_id,
                "page_ctx": ctx,
                "x": mem["x"],
                "y": mem["y"],
                "ocr_calls": 0,
                "elapsed_ms": round(ms, 1),
            }

        try:
            after_rows = ah.compact(ah.ocr())
            after_sig = [(r["text"], r["x"], r["y"]) for r in after_rows[:12]]
        except Exception:
            after_rows, after_sig = [], None

        hits = [r for r in after_rows if target_text.lower() in r["text"].lower()]
        hits.sort(key=lambda r: (r["text"].lower().strip() != target_text.lower().strip(), len(r["text"])))
        if hits and _dist(hits[0]["x"], hits[0]["y"], mem["x"], mem["y"]) > 40.0:
            el = hits[0]
            ah.tap(el["x"], el["y"])
            remember_element("android", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=True, page_ctx=ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "auto_healed",
                "app_id": app_id,
                "page_ctx": ctx,
                "x": el["x"],
                "y": el["y"],
                "ocr_calls": 1,
                "elapsed_ms": round(ms, 1),
            }

        if before_sig is None or after_sig != before_sig or not hits:
            remember_element("android", app_id, target_text, mem["x"], mem["y"], mem["elem_type"], healed=False, page_ctx=ctx)
            ms = (time.perf_counter() - t0) * 1000.0
            record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
            return {
                "mode": "memory_hit",
                "app_id": app_id,
                "page_ctx": ctx,
                "x": mem["x"],
                "y": mem["y"],
                "ocr_calls": 1,
                "elapsed_ms": round(ms, 1),
            }

    try:
        el = ah.tap_text(target_text, remember=False)
        remember_element("android", app_id, target_text, el["x"], el["y"], el.get("type", ""), healed=bool(mem), page_ctx=ctx)
        ms = (time.perf_counter() - t0) * 1000.0
        record_perf("android", "android_smart_tap", ms, True, app_id=app_id, args={"text": target_text})
        return {
            "mode": "learned",
            "app_id": app_id,
            "page_ctx": ctx,
            "x": el["x"],
            "y": el["y"],
            "ocr_calls": 1,
            "elapsed_ms": round(ms, 1),
        }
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
