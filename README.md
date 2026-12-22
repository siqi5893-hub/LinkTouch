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
- **统一 AI 智能体操控 API & 双端 MCP Server**：单个 MCP Server 同时暴露 **61 个 iOS + Android 原生工具**（含操作记忆、自动纠错、单链连点 `tap_batch`、技能学习回放与性能统计），内置 `register-mcp.cmd` 一键注册到 **Codex / Claude Code / Cursor**，无需走缓慢的桌面鼠标 Computer Use。
- **四合一轻量智能引擎（`engine.py`，SQLite + JSON 零外部依赖）**：
  - **操作记忆 + 自动纠错**：`smart_tap` / `android_smart_tap` 优先命中记忆坐标并校验页面变化，App 改版按钮移位时自动重新识别并刷新记忆。
  - **技能学习与回放**：`save_skill` / `run_skill` 将成功动作序列保存为带 `{param}` 占位符的可复用技能一键回放。
  - **性能统计**：`engine_stats` / `phone-harness.cmd stats` 实时统计每个工具的耗时（ms）、成功率与 Top 失败原因。
- **极速单行 CLI 命令**：`phone-harness.cmd` 与 `android-harness.cmd` 均支持 `ocr`、`find`、`open`、`tap`、`tap-text`、`scroll`、`type` 等单行命令，专为终端 Agent 优化。

### 快速上手（懒人推荐：直接双击 `LinkTouch.exe`）

#### 方式一：下载带图标的桌面图形启动器（最省事）
1. 前往本仓库右侧 [**Releases**](https://github.com/siqi5893-hub/LinkTouch/releases/latest) 下载 **`LinkTouch-v1.4.1-Windows.zip`** 并解压；
2. 直接双击根目录带图标的 **`LinkTouch.exe`**，在图形界面中一键点击：
   - **⚙ 一键安装 Python 依赖** → **🔌 一键注册双端 MCP**
   - **▶ 启动 iPhone 控制台 (`8770`)** / **▶ 启动安卓控制台 (`8771`)** / **📶 Wi-Fi 无线调试**

#### 方式二：手动命令行启动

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

- **方式 A：一键注册双端 MCP Server（强烈推荐，比鼠标 Computer Use 快 5～10 倍）**
  直接双击或运行根目录的 **`register-mcp.cmd`**，会自动生成项目 `.mcp.json` 并注册到本机已安装的 **OpenAI Codex CLI、Claude Code、Cursor**。也可手动添加到 `mcp_config.json`：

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

- **方式 B：极速单行 CLI / 读取 `AGENTS.md`**
  终端 Agent 可直接执行单行命令（iOS 用 `phone-harness.cmd`，安卓用 `android-harness.cmd`）：
  ```bat
  phone-harness.cmd ocr
  phone-harness.cmd open 淘宝
  phone-harness.cmd tap-text 搜索
  android-harness.cmd ocr
  android-harness.cmd tap-text 设置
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
- **Unified Dual-Platform MCP Server & Intelligence Engine (61 Native Tools)**: Exposes iOS + Android controls (with 5x–17x faster XML UI-tree reading & single-chain `tap_batch`) plus **Context-Aware Operation Memory & Auto-Correction** (`smart_tap` / `android_smart_tap`), **Parameterized Skill Learning & Replay** (`save_skill` / `run_skill`), and **Performance Stats** (`engine_stats`), all backed by local SQLite/JSON with zero external dependencies. Run `register-mcp.cmd` to register automatically with **OpenAI Codex CLI, Claude Code, and Cursor**.

### Quick Start

#### Option 1: Desktop GUI Launcher (Recommended)
1. Download **`LinkTouch-v1.4.1-Windows.zip`** from [**Releases**](https://github.com/siqi5893-hub/LinkTouch/releases/latest) and extract it.
2. Double-click **`LinkTouch.exe`** for one-click iPhone/Android live viewers, Wi-Fi debugging, dependency setup, and MCP registration.

#### Option 2: CLI Setup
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
