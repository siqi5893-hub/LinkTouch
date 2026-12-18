<div align="center">

# 灵触 LinkTouch

**Dual-Platform (iOS & Android) Real-Device Live Viewer & AI Agent Controller**  
**iPhone (iOS) + 安卓 (Android) 双端真机实时投屏与 AI 智能体操控工具**

[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows)](https://github.com/siqi5893-hub/LinkTouch)
[![Mobile](https://img.shields.io/badge/Mobile-iOS%2017%2B%20%7C%20Android%208%2B-3DDC84)](https://github.com/siqi5893-hub/LinkTouch)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-Supported-6E56CF)](https://modelcontextprotocol.io/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[简体中文](#简体中文) · [English](#english)

</div>

---

<a id="简体中文"></a>

## 简体中文

**灵触（LinkTouch）** 是一款轻量级、本地优先的真机实时投屏与自动化操控工具，同时支持 **iPhone (iOS 17+)** 和 **安卓 (Android)**。你可以直接在电脑浏览器中点击、滑动、输入文字操控手机，也可以通过统一的 Python API 或 **MCP Server** 让 AI 智能体（Antigravity、Cursor、Claude Code、Codex 等）“先看后点”地操控真实设备。

### 核心特性

- **双端真机统一支持**
  - **iPhone (iOS 17+)**：基于 `pymobiledevice3` 隧道 + WebDriverAgent，仅监听本机回环 `127.0.0.1`，局域网不可访问。
  - **安卓 (Android)**：基于 `ADB` + `uiautomator2`，原生支持中文输入、系统返回键与多任务键。
- **中文实时投屏网页控制台**
  - iPhone 控制台：`http://127.0.0.1:8770`（支持点击/拖动/键盘输入、剪贴板与图片提取、一键无限自动刷视频且操控自动暂停）。
  - 安卓控制台：`http://127.0.0.1:8771`（支持实时投屏、右键返回、中文输入、一键启动常用应用）。
- **安卓 Wi-Fi 无线调试**：内置 `android-wifi.cmd`，支持“插线一键转无线”与 Android 11+ 配对码纯无线连接，拔掉数据线照样稳定使用。
- **统一 AI 智能体操控 API & MCP Server**：iOS 与安卓提供同名核心接口（`ocr()`、`compact()`、`tap()`、`tap_text()`、`swipe()`、`type_text()`、`open_app()` 等），开箱即用。

### 快速上手（2 分钟）

#### 1. 环境准备
- 安装 **Python 3.10+**（安装时勾选 `Add Python to PATH`）。
- **安卓用户**：安装 Android Platform-Tools（将 `adb` 加入系统 `PATH`），手机开启 **USB 调试**（小米/OPPO/vivo 请同时开启 **USB 调试（安全设置）**）。
- **iPhone 用户**：通过 USB 连接电脑并在手机上点击“信任此电脑”。

#### 2. 一键安装依赖
下载并解压本仓库后，双击根目录的 **`setup.cmd`**，等待提示 `[OK] Setup complete!` 即可。

#### 3. 常用启停脚本

| 功能 | 启动脚本 | 网页控制台 |
| :--- | :--- | :--- |
| 启动 iPhone 控制台 | `start-iphone.cmd` | `http://127.0.0.1:8770` |
| 关闭 iPhone 服务（消水印） | `stop-iphone.cmd` | — |
| 启动安卓控制台 | `start-android.cmd` | `http://127.0.0.1:8771` |
| 安卓无线调试连接 | `android-wifi.cmd` | — |
| 关闭安卓控制台 | `stop-android.cmd` | — |

### AI Agent / MCP 接入

- **方式 A（推荐）**：用 Antigravity / Cursor / Claude Code 打开本项目目录，让 Agent 先阅读 `AGENTS.md` 即可直接调用 Python API 操控手机。
- **方式 B（MCP Server）**：在 AI 客户端的 `mcp_config.json` 中添加（将 `D:\\LinkTouch` 替换为实际路径）：

```json
{
  "mcpServers": {
    "linktouch": {
      "command": "py",
      "args": ["-m", "phone_harness", "mcp"],
      "env": {
        "PYTHONPATH": "D:\\LinkTouch\\src"
      }
    }
  }
}
```

### 更多文档
- 更新日志：[CHANGELOG.md](CHANGELOG.md)
- 安装与 Agent 接入指南：[SETUP_AND_AGENT.md](SETUP_AND_AGENT.md)
- 完整使用手册：[docs/USER_GUIDE.md](docs/USER_GUIDE.md)

---

<a id="english"></a>

## English

**LinkTouch** is a lightweight, local-first real-device screen mirroring and automation toolkit supporting both **iPhone (iOS 17+)** and **Android**. Control your physical phones directly from a local web console, or connect AI coding agents (Antigravity, Cursor, Claude Code, Codex, etc.) via a unified Python API or **Model Context Protocol (MCP)**.

### Key Features

- **Dual-Platform Real-Device Control**
  - **iPhone (iOS 17+)**: Powered by `pymobiledevice3` userspace tunnel + WebDriverAgent, bound strictly to `127.0.0.1` (loopback-only).
  - **Android**: Powered by `ADB` + `uiautomator2`, with native Unicode/Chinese text input and hardware navigation keys (`back`, `home`, `recents`).
- **Local Web Consoles**
  - **iPhone Viewer** (`http://127.0.0.1:8770`): Live screen, click/drag/type, clipboard & image extraction, and an auto-swipe toggle that pauses automatically upon human interaction.
  - **Android Viewer** (`http://127.0.0.1:8771`): Live screen, right-click back, quick app launcher, and text input.
- **Wireless Android Debugging (Wi-Fi ADB)**: Built-in interactive menu (`android-wifi.cmd`) supporting both one-click USB-to-Wi-Fi (`adb tcpip 5555`) and Android 11+ wireless pairing.
- **Unified Agent API & MCP Server**: Consistent accessibility-tree perception (`ocr()`, `compact()`) and actions (`tap()`, `tap_text()`, `swipe()`, `type_text()`, `open_app()`) across iOS and Android.

### Quick Start

1. **Prerequisites**
   - Install **Python 3.10+** (check *Add Python to PATH*).
   - **Android**: Install Android Platform-Tools (`adb` on `PATH`) and enable **USB Debugging** (Xiaomi/OPPO/vivo also require **USB Debugging (Security Settings)**).
   - **iPhone**: Connect via USB and tap **Trust This Computer**.
2. **Install Dependencies**
   - Run `setup.cmd` (or `pip install -r requirements.txt uiautomator2`).
3. **Launch**
   - iPhone: Run `start-iphone.cmd` → open `http://127.0.0.1:8770`
   - Android: Run `start-android.cmd` → open `http://127.0.0.1:8771`

### Connect to AI Agents (MCP)

Add the following to your MCP client configuration (replace `D:\\LinkTouch` with your actual folder path):

```json
{
  "mcpServers": {
    "linktouch": {
      "command": "py",
      "args": ["-m", "phone_harness", "mcp"],
      "env": {
        "PYTHONPATH": "D:\\LinkTouch\\src"
      }
    }
  }
}
```

### Security & Privacy Notes
- All local web consoles and WDA ports bind exclusively to `127.0.0.1`.
- Sensitive actions (payments, logins, CAPTCHAs, external messaging) require explicit human confirmation.

### License
Distributed under the [MIT License](LICENSE).
