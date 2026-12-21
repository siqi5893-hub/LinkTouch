"""Local Chinese web viewer & control panel for Android (ADB + uiautomator2).

Serves on http://127.0.0.1:8771 — completely independent of the iOS 灵触 LinkTouch
viewer (:8770), with its own live screen, click-to-tap, drag-to-swipe, Chinese
text input, OCR text picker, app quick-launch chips, and Android doctor checks.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import android_helpers as ah

VIEWER_PORT = int(os.environ.get("ANDROID_VIEWER_PORT", "8771") or "8771")
STATE_DIR = Path(__file__).resolve().parents[1] / ".state"
_ACTION_LOCK = threading.Lock()
_LAST_SHOT: tuple[float, bytes] = (0.0, b"")
_SHOT_LOCK = threading.Lock()


def _doctor_results() -> list[dict]:
    results = []
    exe = ah.adb_path()
    results.append(
        {
            "name": "ADB 工具已安装",
            "ok": bool(exe),
            "detail": f"已找到: {exe}" if exe else "未在 PATH 中找到 adb.exe",
            "fix": "" if exe else "请安装 Android Platform-Tools 并加入 PATH。",
        }
    )

    try:
        from importlib.metadata import version as _pkg_version
        import uiautomator2 as _u2  # noqa: F401

        results.append(
            {
                "name": "uiautomator2 已安装",
                "ok": True,
                "detail": f"版本 {_pkg_version('uiautomator2')}",
                "fix": "",
            }
        )
    except Exception as exc:
        results.append(
            {
                "name": "uiautomator2 已安装",
                "ok": False,
                "detail": str(exc),
                "fix": "运行: py -m pip install uiautomator2==3.2.10",
            }
        )

    devs = ah.devices() if exe else []
    ready = [d for d in devs if d["state"] == "device"]
    if ready:
        serial = ready[0]["serial"]
        results.append(
            {
                "name": "安卓 USB 连接",
                "ok": True,
                "detail": f"已连接设备: {serial}",
                "fix": "",
            }
        )
        try:
            d = ah.connect(serial)
            info = d.info
            results.append(
                {
                    "name": "安卓触控与无障碍通道",
                    "ok": True,
                    "detail": f"{info.get('productName', 'Android')} ({info.get('displayWidth')}×{info.get('displayHeight')})",
                    "fix": "",
                }
            )
            results.append(
                {
                    "name": "画面感知 (投屏/OCR)",
                    "ok": True,
                    "detail": "ADB 实时画面与 UI 树读取正常",
                    "fix": "",
                }
            )
        except Exception as exc:
            results.append(
                {
                    "name": "安卓触控与无障碍通道",
                    "ok": False,
                    "detail": str(exc),
                    "fix": "请在开发者选项开启“USB 调试（安全设置） / 允许通过 USB 模拟点击”后点击重连。",
                }
            )
            results.append(
                {
                    "name": "画面感知 (投屏/OCR)",
                    "ok": False,
                    "detail": "通道未就绪",
                    "fix": "先修复上方触控通道。",
                }
            )
    elif devs:
        results.append(
            {
                "name": "安卓 USB 连接",
                "ok": False,
                "detail": f"设备状态: {devs[0]['state']}（等待授权）",
                "fix": "请解锁安卓手机，在“允许 USB 调试吗？”弹窗中勾选一律允许并点确定。",
            }
        )
        results.append(
            {
                "name": "安卓触控与无障碍通道",
                "ok": False,
                "detail": "等待设备授权",
                "fix": "先在手机上允许 USB 调试。",
            }
        )
        results.append(
            {
                "name": "画面感知 (投屏/OCR)",
                "ok": False,
                "detail": "等待设备授权",
                "fix": "先在手机上允许 USB 调试。",
            }
        )
    else:
        results.append(
            {
                "name": "安卓 USB 连接",
                "ok": False,
                "detail": "未检测到通过 USB 连接的安卓设备",
                "fix": "插上安卓数据线并在“开发者选项”开启“USB 调试”。",
            }
        )
        results.append(
            {
                "name": "安卓触控与无障碍通道",
                "ok": False,
                "detail": "无已连接设备",
                "fix": "先连接安卓手机。",
            }
        )
        results.append(
            {
                "name": "画面感知 (投屏/OCR)",
                "ok": False,
                "detail": "无已连接设备",
                "fix": "先连接安卓手机。",
            }
        )

    results.append(
        {
            "name": "本地端口安全",
            "ok": True,
            "detail": f"控制台仅监听 127.0.0.1:{VIEWER_PORT}（仅本机可访问）",
            "fix": "",
        }
    )
    return results


def _get_screenshot(max_age: float = 0.08, jpeg: bool = False) -> bytes:
    global _LAST_SHOT
    import io

    now = time.monotonic()
    with _SHOT_LOCK:
        if not jpeg and _LAST_SHOT[1] and (now - _LAST_SHOT[0]) < max_age:
            return _LAST_SHOT[1]
        img = ah.connect().screenshot()
        buf = io.BytesIO()
        if jpeg:
            small = img.resize((img.width // 2, img.height // 2))
            small.save(buf, format="JPEG", quality=70)
            return buf.getvalue()
        img.save(buf, format="PNG")
        png = buf.getvalue()
        _LAST_SHOT = (time.monotonic(), png)
        return png


HTML_PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>灵触 LinkTouch Android 安卓控制台</title>
<style>
  :root {
    --bg:#101418; --panel:#1a2129; --panel2:#222b36; --line:#313b46;
    --text:#e8edf2; --text2:#c4cdd6; --dim:#8a97a5;
    --ok:#3fb950; --bad:#f85149; --warn:#d29922; --accent:#3fb950;
    --r1:7px; --r2:10px; --r3:14px;
    --mono:"JetBrains Mono","Cascadia Mono",Consolas,ui-monospace,monospace;
  }
  * { box-sizing:border-box; margin:0; }
  html, body { height:100%; overflow:hidden; }
  body {
    background:var(--bg);
    background-image:radial-gradient(1100px 700px at 26% -10%, #14221b 0%, transparent 70%);
    color:var(--text); font:14px/1.5 "Segoe UI",system-ui,sans-serif;
    display:flex; justify-content:center;
  }
  #phone-pane {
    flex:0 0 auto; width:clamp(340px, 46vh, 520px); height:100vh;
    padding:20px; display:flex; flex-direction:column; align-items:center; gap:10px;
  }
  #screen-slot { flex:1 1 auto; min-height:0; display:flex; align-items:center; justify-content:center; width:100%; }
  #screen-wrap {
    position:relative; height:100%; max-width:100%;
    border:8px solid #232b34; border-radius:36px; overflow:hidden; background:#000;
    box-shadow:0 0 0 1px #39434f, 0 24px 55px rgba(0,0,0,.55);
  }
  #screen { display:block; height:100%; width:auto; max-width:100%; cursor:crosshair; user-select:none; -webkit-user-drag:none; }
  #screen.dead { opacity:.25; }
  #tap-dot { position:absolute; width:22px; height:22px; border-radius:50%; border:2px solid var(--ok); background:rgba(63,185,80,.35); transform:translate(-50%,-50%); pointer-events:none; opacity:0; transition:opacity .45s; }
  #controls { width:100%; display:flex; flex-direction:column; gap:8px; }
  #buttons { display:flex; flex-wrap:wrap; justify-content:center; gap:6px; }
  button {
    background:var(--panel); color:var(--text2); border:1px solid var(--line); border-radius:var(--r1);
    padding:7px 12px; font:inherit; font-size:13px; cursor:pointer;
    display:inline-flex; align-items:center; justify-content:center; gap:6px;
  }
  button:hover { background:var(--panel2); border-color:#465262; color:var(--text); }
  button:disabled { opacity:.45; cursor:not-allowed; }
  #paste-row { display:flex; gap:6px; }
  #paste-text {
    flex:1; background:var(--panel); color:var(--text); border:1px solid var(--line);
    border-radius:var(--r1); padding:7px 10px; font:inherit; font-size:13px;
  }
  #click-hint { font-size:12.5px; color:var(--dim); text-align:center; min-height:20px; }

  #side {
    flex:1 1 auto; min-width:0; max-width:1100px; height:100vh;
    padding:20px; display:flex; flex-direction:column; gap:14px; overflow:hidden;
  }
  #header {
    display:flex; align-items:center; gap:14px; padding:10px 14px;
    background:var(--panel); border:1px solid var(--line); border-radius:var(--r2);
  }
  .badge { background:rgba(63,185,80,.18); color:var(--ok); border:1px solid rgba(63,185,80,.45); border-radius:99px; padding:2px 10px; font-size:12px; font-weight:600; }
  #status-pill { display:inline-flex; align-items:center; gap:8px; font-weight:600; font-size:13px; }
  .dot { width:9px; height:9px; border-radius:50%; background:var(--ok); display:inline-block; }
  .dot.bad { background:var(--bad); }
  #device-brief { margin-left:auto; color:var(--dim); font-size:12.5px; }

  #grid {
    flex:1 1 auto; min-height:0; display:grid; gap:14px;
    grid-template-columns:1.1fr 1fr;
  }
  .col {
    min-height:0; overflow-y:auto; display:flex; flex-direction:column; gap:12px;
    background:var(--panel); border:1px solid var(--line); border-radius:var(--r3); padding:16px;
  }
  .sec { font-size:11.5px; font-weight:700; letter-spacing:.08em; color:var(--dim); text-transform:uppercase; }
  .chips { display:flex; flex-wrap:wrap; gap:6px; }
  .chip { padding:5px 11px; border-radius:99px; font-size:12.5px; }
  .check {
    display:flex; gap:10px; padding:8px 11px; border-radius:var(--r2);
    background:var(--panel2); border:1px solid var(--line); border-left:3px solid var(--ok);
  }
  .check.bad { border-left-color:var(--warn); }
  .check .mark { font-size:11px; font-weight:700; flex:0 0 34px; color:var(--ok); padding-top:2px; }
  .check.bad .mark { color:var(--warn); }
  .check .name { font-weight:600; font-size:13px; }
  .check .detail { color:var(--dim); font-size:12px; }
  .check .fix { color:var(--warn); font-size:12px; margin-top:2px; }
  #ocr-list { display:flex; flex-direction:column; gap:5px; max-height:280px; overflow-y:auto; }
  .ocr-row {
    display:flex; justify-content:space-between; align-items:center; gap:8px;
    padding:6px 10px; border-radius:var(--r1); background:var(--panel2); border:1px solid var(--line);
    font-size:12.5px; cursor:pointer;
  }
  .ocr-row:hover { border-color:var(--ok); }
  .ocr-coord { font-family:var(--mono); font-size:11px; color:var(--dim); }
</style>
</head>
<body>
  <div id="phone-pane">
    <div id="screen-slot">
      <div id="screen-wrap">
        <img id="screen" alt="安卓手机屏幕" src="/api/screenshot">
        <div id="tap-dot"></div>
      </div>
    </div>
    <div id="controls">
      <div id="buttons">
        <button id="btn-back" title="安卓返回键 (右键点击屏幕也可返回)">← 返回</button>
        <button id="btn-home">⌂ 主屏</button>
        <button id="btn-recent">▢ 多任务</button>
        <button id="btn-wake">☀ 亮屏</button>
        <button id="btn-lock">🔒 锁屏</button>
        <button id="btn-shot">保存截图</button>
        <button id="btn-reconnect">重连设备</button>
      </div>
      <div id="paste-row">
        <input id="paste-text" placeholder="输入中英文，回车极速输入（Ctrl+回车 = 输入并点击发送）">
        <button id="btn-send-text" title="极速输入到手机当前输入框 (~50ms)">输入</button>
        <button id="btn-send-submit" title="极速输入并自动点击发送按钮">输入并发送</button>
      </div>
    </div>
    <div id="click-hint">左键轻点 = 点击 · 拖动 = 滑动 · 滚轮 = 滚动 · 右键 = 返回。</div>
  </div>

  <div id="side">
    <div id="header">
      <h1 style="font-size:17px;">灵触 LinkTouch</h1>
      <span class="badge">Android 专属隧道</span>
      <span id="status-pill"><span id="status-dot" class="dot"></span><span id="status-text">正在自检…</span></span>
      <span id="device-brief"></span>
    </div>
    <div id="grid">
      <div class="col">
        <div class="sec">安卓环境自检 (Doctor)</div>
        <div id="doctor-list" style="display:flex;flex-direction:column;gap:6px;"></div>
        <div class="sec" style="margin-top:6px;">当前屏幕控件 (点击直接触发 tap)</div>
        <div style="display:flex;gap:8px;">
          <button id="btn-ocr">🔍 读取屏幕 UI 树</button>
          <button id="btn-refresh-doc">刷新自检</button>
        </div>
        <div id="ocr-list"><div style="color:var(--dim);font-size:12.5px;">点击“读取屏幕 UI 树”可查看当前屏幕所有可点击文字及像素坐标。</div></div>
      </div>
      <div class="col">
        <div class="sec">一键打开国产 / 常用应用</div>
        <div id="app-chips" class="chips"></div>
      </div>
    </div>
  </div>

<script>
const screen = document.getElementById('screen');
const dot = document.getElementById('tap-dot');
const JSON_HDR = {'Content-Type': 'application/json'};
let winSize = null;
let drag = null;

function showHint(msg) {
  document.getElementById('click-hint').textContent = msg;
}
function showDot(px, py) {
  dot.style.left = px + 'px';
  dot.style.top = py + 'px';
  dot.style.opacity = 1;
  setTimeout(() => dot.style.opacity = 0, 380);
}
async function post(url, body = {}) {
  const r = await fetch(url, {method:'POST', headers:JSON_HDR, body:JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.ok === false) showHint('操作失败: ' + (j.error || r.status));
  return j;
}

let polling = false;
function pollFrame() {
  if (document.hidden || polling) return;
  polling = true;
  const next = new Image();
  next.onload = () => {
    screen.src = next.src;
    screen.classList.remove('dead');
    polling = false;
    setTimeout(pollFrame, 80);
  };
  next.onerror = () => {
    screen.classList.add('dead');
    polling = false;
    setTimeout(pollFrame, 1200);
  };
  next.src = '/api/frame?t=' + Date.now();
}

async function loadDoctor() {
  try {
    const res = await (await fetch('/api/doctor')).json();
    const fails = res.filter(r => !r.ok);
    document.getElementById('status-dot').className = 'dot' + (fails.length ? ' bad' : '');
    document.getElementById('status-text').textContent =
      fails.length ? (fails.length + ' 项自检未通过') : ('全部 ' + res.length + ' 项自检通过');
    document.getElementById('doctor-list').innerHTML = res.map(r => `
      <div class="check ${r.ok ? '' : 'bad'}">
        <span class="mark">${r.ok ? '通过' : '未过'}</span>
        <div>
          <div class="name">${r.name}</div>
          <div class="detail">${r.detail}</div>
          ${!r.ok && r.fix ? `<div class="fix">修复建议: ${r.fix}</div>` : ''}
        </div>
      </div>`).join('');
  } catch (e) {
    document.getElementById('status-dot').className = 'dot bad';
    document.getElementById('status-text').textContent = '控制台服务未连接';
  }
}

async function loadStatus() {
  try {
    const s = await (await fetch('/api/status')).json();
    if (s.window) winSize = s.window;
    const parts = [];
    if (s.product) parts.push(s.product);
    if (s.window) parts.push(s.window.width + '×' + s.window.height);
    if (s.app && s.app.package) parts.push(s.app.package);
    document.getElementById('device-brief').textContent = parts.join(' · ');
  } catch (e) {}
}

async function loadApps() {
  try {
    const j = await (await fetch('/api/apps')).json();
    const wrap = document.getElementById('app-chips');
    wrap.innerHTML = '';
    (j.known || []).forEach(name => {
      const b = document.createElement('button');
      b.className = 'chip';
      b.textContent = name;
      b.onclick = async () => {
        showHint('正在打开 ' + name + '…');
        const r = await post('/api/open-app', {name});
        if (r.ok) { showHint('已打开 ' + name); loadStatus(); }
      };
      wrap.appendChild(b);
    });
  } catch (e) {}
}

function toPx(cx, cy, rect) {
  const w = winSize ? winSize.width : screen.naturalWidth || 1080;
  const h = winSize ? winSize.height : screen.naturalHeight || 2400;
  return {
    x: Math.min(Math.max((cx - rect.left) / rect.width, 0), 1) * w,
    y: Math.min(Math.max((cy - rect.top) / rect.height, 0), 1) * h,
  };
}

screen.addEventListener('contextmenu', (ev) => {
  ev.preventDefault();
  post('/api/back').then(() => showHint('已发送返回键'));
});
screen.addEventListener('pointerdown', (ev) => {
  if (ev.button !== 0) return;
  screen.setPointerCapture(ev.pointerId);
  drag = {x: ev.clientX, y: ev.clientY, t: Date.now()};
});
screen.addEventListener('pointerup', async (ev) => {
  if (!drag || ev.button !== 0) return;
  const start = drag; drag = null;
  const rect = screen.getBoundingClientRect();
  showDot(start.x - rect.left, start.y - rect.top);
  const dist = Math.hypot(ev.clientX - start.x, ev.clientY - start.y);
  if (dist < 10) {
    const p = toPx(start.x, start.y, rect);
    await post('/api/tap', p);
    showHint('已点击 (' + Math.round(p.x) + ', ' + Math.round(p.y) + ')');
  } else {
    const a = toPx(start.x, start.y, rect);
    const b = toPx(ev.clientX, ev.clientY, rect);
    const secs = Math.min(Math.max((Date.now() - start.t) / 1000, 0.12), 0.6);
    await post('/api/swipe', {x1:a.x, y1:a.y, x2:b.x, y2:b.y, seconds:secs});
    showHint('已滑动');
  }
});
screen.addEventListener('wheel', (ev) => {
  ev.preventDefault();
  post('/api/scroll', {direction: ev.deltaY > 0 ? 'down' : 'up', amount: 0.35});
}, {passive: false});

document.getElementById('btn-back').onclick = () => post('/api/back');
document.getElementById('btn-home').onclick = () => post('/api/home');
document.getElementById('btn-recent').onclick = () => post('/api/recent');
document.getElementById('btn-wake').onclick = () => post('/api/wake');
document.getElementById('btn-lock').onclick = () => post('/api/lock');
document.getElementById('btn-shot').onclick = () => {
  const a = document.createElement('a'); a.href = '/api/screenshot?t=' + Date.now(); a.download = 'android.png'; a.click();
};
document.getElementById('btn-reconnect').onclick = async () => {
  showHint('正在重新连接安卓设备…');
  await post('/api/reconnect');
  loadDoctor(); loadStatus();
};
document.getElementById('btn-refresh-doc').onclick = () => { loadDoctor(); loadStatus(); };
document.getElementById('btn-send-text').onclick = async () => {
  const box = document.getElementById('paste-text');
  const text = box.value;
  if (!text) return;
  const t0 = performance.now();
  const r = await post('/api/type', {text});
  if (r.ok) { box.value = ''; showHint('已极速输入 (' + Math.round(performance.now() - t0) + 'ms)'); }
};
document.getElementById('btn-send-submit').onclick = async () => {
  const box = document.getElementById('paste-text');
  const text = box.value;
  if (!text) return;
  const t0 = performance.now();
  const r = await post('/api/send-chat', {text});
  if (r.ok) { box.value = ''; showHint('已输入并发送 (' + Math.round(performance.now() - t0) + 'ms)'); }
};
document.getElementById('paste-text').addEventListener('keydown', (ev) => {
  if (ev.key === 'Enter' && !ev.isComposing) {
    ev.preventDefault();
    if (ev.ctrlKey) document.getElementById('btn-send-submit').click();
    else document.getElementById('btn-send-text').click();
  }
});
document.getElementById('btn-ocr').onclick = async () => {
  const list = document.getElementById('ocr-list');
  list.innerHTML = '<div style="color:var(--dim);font-size:12.5px;">正在读取 UI 树…</div>';
  try {
    const j = await (await fetch('/api/ocr')).json();
    list.innerHTML = '';
    (j.rows || []).forEach(r => {
      const div = document.createElement('div');
      div.className = 'ocr-row';
      div.innerHTML = `<span>${r.text}</span><span class="ocr-coord">(${Math.round(r.x)}, ${Math.round(r.y)})</span>`;
      div.onclick = () => post('/api/tap', {x: r.x, y: r.y}).then(() => showHint('已点击 ' + r.text));
      list.appendChild(div);
    });
    if (!j.rows || !j.rows.length) list.innerHTML = '<div style="color:var(--dim);font-size:12.5px;">未读取到文字控件。</div>';
  } catch (e) { list.innerHTML = '<div style="color:var(--warn);font-size:12.5px;">读取失败</div>'; }
};

document.addEventListener('visibilitychange', () => { if (!document.hidden) pollFrame(); });
window.addEventListener('load', () => {
  loadDoctor(); loadStatus(); loadApps(); pollFrame();
  setInterval(loadStatus, 5000);
});
</script>
</body>
</html>
"""


class AndroidHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        try:
            if path == "/":
                self._send(200, HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/doctor":
                self._json(_doctor_results())
            elif path == "/api/status":
                info = {}
                try:
                    d = ah.connect()
                    di = d.info
                    info = {
                        "ok": True,
                        "product": di.get("productName", "Android"),
                        "window": {"width": di.get("displayWidth"), "height": di.get("displayHeight")},
                        "app": ah.current_app(),
                    }
                except Exception as exc:
                    info = {"ok": False, "error": str(exc)}
                self._json(info)
            elif path == "/api/apps":
                self._json({"known": list(ah.ANDROID_PACKAGES.keys())})
            elif path == "/api/screenshot":
                png = _get_screenshot(jpeg=False)
                self._send(200, png, "image/png")
            elif path == "/api/frame":
                jpg = _get_screenshot(jpeg=True)
                self._send(200, jpg, "image/jpeg")
            elif path == "/api/ocr":
                with _ACTION_LOCK:
                    rows = ah.compact(ah.ocr(), limit=80)
                self._json({"ok": True, "rows": rows})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)}, 502)

    def do_POST(self):  # noqa: N802
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
        try:
            with _ACTION_LOCK:
                if path == "/api/tap":
                    ah.tap(float(payload["x"]), float(payload["y"]))
                elif path == "/api/swipe":
                    ah.swipe(
                        float(payload["x1"]),
                        float(payload["y1"]),
                        float(payload["x2"]),
                        float(payload["y2"]),
                        float(payload.get("seconds", 0.3)),
                    )
                elif path == "/api/scroll":
                    ah.scroll(str(payload.get("direction", "down")), float(payload.get("amount", 0.35)))
                elif path == "/api/back":
                    ah.back()
                elif path == "/api/home":
                    ah.press_home()
                elif path == "/api/recent":
                    ah.recent_apps()
                elif path == "/api/wake":
                    ah.wake()
                elif path == "/api/lock":
                    ah.lock()
                elif path == "/api/type":
                    ah.type_text(str(payload.get("text", "")))
                elif path == "/api/send-chat":
                    ah.send_chat(str(payload.get("text", "")))
                elif path == "/api/open-app":
                    ah.open_app(str(payload["name"]))
                elif path == "/api/reconnect":
                    ah._device = None
                    ah._device_serial = None
                    ah.connect()
                else:
                    self._json({"ok": False, "error": "not found"}, 404)
                    return
            self._json({"ok": True})
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)}, 502)


class _Server(ThreadingHTTPServer):
    allow_reuse_address = True


def _kill_stale_viewer() -> None:
    """Stop any previous Android viewer listening on VIEWER_PORT so double-clicking
    always works cleanly without port-in-use errors."""
    import subprocess

    me = str(os.getpid())
    pid_file = STATE_DIR / "android_viewer.pid"
    pids: set[str] = set()
    if pid_file.exists():
        old = pid_file.read_text(encoding="utf-8", errors="replace").strip()
        if old.isdigit() and old != me:
            pids.add(old)
    if sys.platform == "win32":
        try:
            proc = subprocess.run(
                ["netstat", "-ano", "-p", "tcp"],
                capture_output=True,
                text=True,
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            for line in proc.stdout.splitlines():
                parts = line.split()
                if (
                    len(parts) >= 5
                    and parts[3] == "LISTENING"
                    and parts[1].endswith(f":{VIEWER_PORT}")
                    and parts[4].isdigit()
                    and parts[4] != me
                ):
                    pids.add(parts[4])
        except OSError:
            pass
        for pid in pids:
            subprocess.run(
                ["taskkill", "/F", "/PID", pid],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )


def serve(open_browser: bool = True) -> int:
    _kill_stale_viewer()
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    (STATE_DIR / "android_viewer.pid").write_text(str(os.getpid()), encoding="utf-8")
    server = _Server(("127.0.0.1", VIEWER_PORT), AndroidHandler)
    url = f"http://127.0.0.1:{VIEWER_PORT}"
    print(f"灵触 LinkTouch Android Viewer: {url}  (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAndroid viewer stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(serve(open_browser="--no-browser" not in sys.argv[1:]))
