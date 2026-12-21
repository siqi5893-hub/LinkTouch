"""LinkTouch (灵触) Desktop GUI Launcher.

Package as a single-file LinkTouch.exe placed in the LinkTouch root directory so
users can double-click one icon to launch iPhone/Android live viewers, Wi-Fi
debugging, one-click environment setup, and MCP registration for AI Agents.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import scrolledtext


def get_app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


APP_ROOT = get_app_root()


class LinkTouchApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("灵触 LinkTouch — 双端真机投屏与 AI 操控控制台")
        self.root.geometry("620x560")
        self.root.resizable(False, False)
        self.root.configure(bg="#0d1117")

        ico = APP_ROOT / "assets" / "linktouch.ico"
        if ico.exists():
            try:
                self.root.iconbitmap(str(ico))
            except Exception:
                pass

        self._build_ui()
        self.log(f"工作目录：{APP_ROOT}")
        self.log("提示：首次使用请先点击下方「一键安装环境」与「一键注册 MCP」。")

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg="#0d1117", pady=14, padx=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="灵触 LinkTouch",
            font=("Microsoft YaHei UI", 18, "bold"),
            fg="#58a6ff",
            bg="#0d1117",
        ).pack(side="left")
        tk.Label(
            header,
            text="v1.3.0  |  iOS + Android 双端真机控制台",
            font=("Microsoft YaHei UI", 10),
            fg="#8b949e",
            bg="#0d1117",
        ).pack(side="right", pady=(6, 0))

        # Section 1: iPhone
        self._section(
            "📱 iPhone (iOS) 实时投屏与操控  —  http://127.0.0.1:8770",
            [
                ("▶ 启动 iPhone 控制台", "#238636", self.start_iphone),
                ("■ 关闭服务 (消水印)", "#da3633", lambda: self.run_cmd("stop-iphone.cmd", "关闭 iPhone 服务")),
                ("🩺 iPhone 环境自检", "#21262d", lambda: self.run_cmd("phone-harness.cmd doctor", "iPhone 环境自检")),
                ("🔧 修复 7 天触控签名", "#21262d", lambda: self.run_cmd("phone-harness.cmd fix-input", "修复 iPhone 触控签名")),
            ],
        )

        # Section 2: Android
        self._section(
            "🤖 安卓 (Android) 实时投屏与操控  —  http://127.0.0.1:8771",
            [
                ("▶ 启动安卓控制台", "#1f6feb", self.start_android),
                ("■ 关闭安卓服务", "#da3633", lambda: self.run_cmd("stop-android.cmd", "关闭安卓服务")),
                ("📶 Wi-Fi 无线调试", "#21262d", lambda: self.open_terminal("android-wifi.cmd", "安卓无线调试")),
                ("🩺 安卓环境自检", "#21262d", lambda: self.run_cmd("android-harness.cmd doctor", "安卓环境自检")),
            ],
        )

        # Section 3: AI Agent & Setup
        self._section(
            "🧠 AI Agent 极速配置与环境初始化（Codex / Claude Code / Cursor）",
            [
                ("⚙ 一键安装 Python 依赖", "#8957e5", lambda: self.open_terminal("setup.cmd", "一键安装环境")),
                ("🔌 一键注册双端 MCP", "#8957e5", lambda: self.run_cmd("register-mcp.cmd --no-pause", "一键注册 MCP")),
                ("📖 打开安装与接入指南", "#21262d", self.open_guide),
                ("🌐 打开 GitHub 主页", "#21262d", lambda: webbrowser.open("https://github.com/siqi5893-hub/LinkTouch")),
            ],
        )

        # Log output box
        log_frame = tk.Frame(self.root, bg="#0d1117", padx=18, pady=6)
        log_frame.pack(fill="both", expand=True)
        tk.Label(
            log_frame,
            text="运行状态日志",
            font=("Microsoft YaHei UI", 9, "bold"),
            fg="#8b949e",
            bg="#0d1117",
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.log_box = scrolledtext.ScrolledText(
            log_frame,
            height=9,
            bg="#161b22",
            fg="#c9d1d9",
            insertbackground="#ffffff",
            font=("Consolas", 9),
            relief="flat",
            bd=6,
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True)

    def _section(self, title: str, buttons: list[tuple[str, str, object]]) -> None:
        frame = tk.Frame(self.root, bg="#161b22", padx=14, pady=10, highlightbackground="#30363d", highlightthickness=1)
        frame.pack(fill="x", padx=18, pady=6)
        tk.Label(
            frame,
            text=title,
            font=("Microsoft YaHei UI", 10, "bold"),
            fg="#e6edf3",
            bg="#161b22",
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        row = tk.Frame(frame, bg="#161b22")
        row.pack(fill="x")
        for idx, (label, color, cmd) in enumerate(buttons):
            btn = tk.Button(
                row,
                text=label,
                command=cmd,
                bg=color,
                fg="#ffffff",
                activebackground="#30363d",
                activeforeground="#ffffff",
                font=("Microsoft YaHei UI", 9),
                relief="flat",
                cursor="hand2",
                padx=8,
                pady=7,
            )
            btn.pack(side="left", expand=True, fill="x", padx=(0 if idx == 0 else 6, 0))

    def log(self, msg: str) -> None:
        def _append() -> None:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", msg.rstrip() + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.root.after(0, _append)

    def _resolve_script(self, cmd_str: str) -> str:
        # Support both LinkTouch English script names and legacy SideTap names
        aliases = {
            "start-iphone.cmd": "sidetap.cmd",
            "stop-iphone.cmd": "关闭SideTap.cmd",
            "start-android.cmd": "启动安卓控制台.cmd",
            "stop-android.cmd": "关闭安卓控制台.cmd",
            "android-wifi.cmd": "安卓无线连接.cmd",
        }
        first = cmd_str.split()[0]
        if not (APP_ROOT / first).exists() and first in aliases and (APP_ROOT / aliases[first]).exists():
            return cmd_str.replace(first, aliases[first], 1)
        return cmd_str

    def start_iphone(self) -> None:
        script = self._resolve_script("start-iphone.cmd")
        self.log(f"正在后台启动 iPhone 控制台 ({script})...")
        subprocess.Popen(
            ["cmd", "/c", str(APP_ROOT / script)],
            cwd=str(APP_ROOT),
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        self.root.after(2200, lambda: webbrowser.open("http://127.0.0.1:8770"))
        self.log("已拉起服务，浏览器将自动打开 http://127.0.0.1:8770")

    def start_android(self) -> None:
        script = self._resolve_script("start-android.cmd")
        self.log(f"正在后台启动安卓控制台 ({script})...")
        subprocess.Popen(
            ["cmd", "/c", str(APP_ROOT / script)],
            cwd=str(APP_ROOT),
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        self.root.after(1500, lambda: webbrowser.open("http://127.0.0.1:8771"))
        self.log("已拉起服务，浏览器将自动打开 http://127.0.0.1:8771")

    def open_terminal(self, script_name: str, label: str) -> None:
        script = self._resolve_script(script_name)
        target = APP_ROOT / script
        if not target.exists():
            self.log(f"[WARN] 未找到脚本：{target}")
            return
        self.log(f"已在新终端窗口打开：{label} ({script})")
        subprocess.Popen(["cmd", "/c", "start", "", str(target)], cwd=str(APP_ROOT))

    def run_cmd(self, cmd_str: str, label: str) -> None:
        resolved = self._resolve_script(cmd_str)
        self.log(f"\n>>> 开始执行：{label} ({resolved})")

        def _worker() -> None:
            try:
                proc = subprocess.run(
                    ["cmd", "/c", resolved],
                    cwd=str(APP_ROOT),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
                )
                out = (proc.stdout or "") + (proc.stderr or "")
                for line in out.strip().splitlines()[:40]:
                    self.log("  " + line)
                self.log(f"<<< 完成：{label} (exit={proc.returncode})")
            except Exception as exc:
                self.log(f"[ERR] {label} 失败: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    def open_guide(self) -> None:
        for name in ("SETUP_AND_AGENT.md", "README.md", "docs/USER_GUIDE.md", "docs/SideTap使用手册.md"):
            p = APP_ROOT / name
            if p.exists():
                os.startfile(str(p))
                self.log(f"已打开文档：{p.name}")
                return
        self.log("[WARN] 未找到本地使用手册")


def main() -> None:
    root = tk.Tk()
    LinkTouchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
