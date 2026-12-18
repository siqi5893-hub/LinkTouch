# 灵触 LinkTouch

> **iPhone (iOS) + 安卓 (Android) 双端真机实时投屏与 AI 智能体操控工具**

灵触 **LinkTouch** 让你通过 USB（或安卓 Wi-Fi 无线调试）在电脑浏览器中实时查看并操控真实手机，同时提供统一的 Python API 与 **MCP Server**，让 AI 智能体（Antigravity、Cursor、Claude Code、Codex 等）能够像人一样“先看后点”操作真机。

---

## 核心特性

- **双端真机支持**：
  - **iPhone (iOS 17+)**：基于 `pymobiledevice3` 隧道 + WebDriverAgent（仅绑定本地回环 `127.0.0.1`，局域网不可访问）。
  - **安卓 (Android)**：基于 `ADB` + `uiautomator2`，原生支持中文输入、系统返回键与多任务键。
- **中文实时投屏网页控制台**：
  - iPhone 控制台：`http://127.0.0.1:8770`（支持点击/拖动/打字、剪贴板与图片提取、一键**无限自动刷视频**且操控自动暂停）。
  - 安卓控制台：`http://127.0.0.1:8771`（支持实时投屏、右键返回、中文输入、一键启动常用国产 App）。
- **安卓无线调试（Wi-Fi ADB）**：内置 `灵触-安卓无线连接.cmd`，支持“插线一键转无线”和 Android 11+ 配对码纯无线连接，拔掉数据线照样用。
- **统一的 AI 智能体操控 API**：iOS 与安卓提供同名函数（`ocr()`、`compact()`、`tap()`、`tap_text()`、`swipe()`、`type_text()`、`open_app()` 等），并支持作为 **MCP Server** 接入主流 AI 客户端。

---

## 快速上手（2 分钟）

### 1. 环境准备
- 安装 **Python 3.10+**（安装时勾选 `Add Python to PATH`）。
- **安卓用户**：安装 Android Platform-Tools（确保 `adb` 在 `PATH` 中），手机开启 **USB 调试**（小米/OPPO/vivo 需同时开启 **USB 调试（安全设置）**）。
- **iPhone 用户**：通过 USB 连接电脑并点击“信任此电脑”。

### 2. 一键安装依赖
双击根目录的 **`一键安装环境.cmd`**，等待提示 `[OK] Setup complete!` 即可。

### 3. 启动使用
| 功能 | 双击脚本 | 访问地址 |
| :--- | :--- | :--- |
| 启动 iPhone 网页控制台 | `启动灵触-iPhone.cmd` | `http://127.0.0.1:8770` |
| 关闭 iPhone 服务（消水印） | `关闭灵触-iPhone.cmd` | — |
| 启动安卓网页控制台 | `启动灵触-安卓.cmd` | `http://127.0.0.1:8771` |
| 安卓无线调试连接 | `灵触-安卓无线连接.cmd` | — |
| 关闭安卓控制台 | `关闭灵触-安卓.cmd` | — |

---

## AI Agent / MCP 接入

### 方式 A：直接读取 `AGENTS.md`（推荐）
用 Antigravity / Cursor / Claude Code 打开本项目目录，让 Agent 先阅读根目录的 `AGENTS.md` 即可直接编写脚本操控手机。

### 方式 B：作为 MCP Server 接入
在你的 AI 客户端 MCP 配置中添加（将 `D:\\LinkTouch` 替换为实际路径）：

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

---

## 详细文档
- 安装与 Agent 接入指南：[安装与Agent接入指南.md](安装与Agent接入指南.md)
- 完整功能使用手册：[docs/灵触LinkTouch使用手册.md](docs/灵触LinkTouch使用手册.md)

## License
本项目基于 [LICENSE](LICENSE) 开源协议发布。
