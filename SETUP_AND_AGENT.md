# 灵触 LinkTouch 安装与 AI Agent 接入指南

> 本工具支持 **iPhone (iOS)** 和 **安卓 (Android)** 双端真机实时投屏与 AI 智能体自动化操控。  
> 推荐使用本目录自带的 **`setup.cmd`**（无需担心 `.exe` 被杀毒软件误报，且天然支持 AI Agent 直接调用）。

---

## 一、首次安装（约 2 分钟）

### 1. 安装基础环境
- **Python 3.10+**：前往 `https://www.python.org/downloads/` 下载安装（安装时务必勾选 **Add Python to PATH**）。
- **安卓用户额外需要**：安装 Android Platform-Tools（`adb`）并把 `adb.exe` 所在目录加入系统环境变量 `PATH`；手机开启 **开发者选项 → USB 调试**（小米/OPPO/vivo 需同时开启 **USB 调试（安全设置）**）。
- **iPhone 用户（Windows 首次完整配置，必看）**：
  1. **安装苹果驱动（iTunes）**：安装苹果官网版 iTunes（非微软商店版优先），插上 iPhone 后在手机上点击 **“信任此电脑”**。
  2. **安装 Node.js 与 `go-ios`**：安装 Node.js 后，在终端执行 `npm install -g go-ios`（用于 iOS 17+ 隧道与开发者镜像挂载）。
  3. **安装 Sideloadly**：前往 `https://sideloadly.io/` 下载安装 **Sideloadly**（用于给 WDA 触控驱动签名并安装到 iPhone）。
  4. **手机开启“开发者模式”**：在 iPhone 打开 **设置 → 隐私与安全性 → 开发者模式**，开启并按提示重启手机。
  5. **首次签名安装 WDA 触控驱动**：运行 `phone-harness.cmd fix-input`（或启动 `start-iphone.cmd` 后在网页点 **“修复触控”**），等自动拉起 **Sideloadly** 后填入 Apple ID 点击 **Start** 完成安装。
  6. **手机信任开发者证书**：安装完成后，在 iPhone 打开 **设置 → 通用 → VPN 与设备管理**，点击你的 Apple ID 证书并选择 **“信任”**。
  7. **开启免弹窗剪贴板同步（推荐）**：在 iPhone 打开 **设置 → WebDriverAgentRunner → 从其他 App 粘贴 → 改为「允许」**，之后使用网页“一键同步剪贴板（手机→电脑）”不再弹出系统询问框。
  8. **7 天续签说明**：免费 Apple ID 签名有效期为 7 天，到期后再次运行 `phone-harness.cmd fix-input` 在 Sideloadly 点一次 **Start** 即可续签新的 7 天。

### 2. 一键安装 Python 依赖
解压本文件夹到任意不含特殊符号的目录（例如 `D:\LinkTouch\`），**双击运行根目录的 `setup.cmd`**，等待提示 `[OK] Setup complete!` 即可。

### 3. 日常使用（直接双击）
- **安卓实时投屏控制台**：双击 `start-android.cmd` → 浏览器打开 `http://127.0.0.1:8771`
- **安卓无线调试（拔线用）**：双击 `android-wifi.cmd`
- **iPhone 实时投屏控制台**：双击 `start-iphone.cmd` → 浏览器打开 `http://127.0.0.1:8770`
- **关闭服务（iPhone 消水印）**：双击 `stop-iphone.cmd` / `stop-android.cmd`

---

## 二、如何让 AI Agent 接入灵触（Codex / Claude Code / Cursor / Antigravity）

### 方式 A：一键注册双端 MCP Server（强烈推荐，彻底告别慢速鼠标 Computer Use）
双击运行根目录的 **`register-mcp.cmd`**（或执行 `py scripts\register_mcp.py`）：
- 自动生成项目级 `.mcp.json`；
- 自动检测并注册到 **OpenAI Codex CLI**（`codex mcp add linktouch`）、**Claude Code**、**Cursor**；
- 同一个 MCP Server 同时提供 **iPhone 工具**（无前缀，如 `ocr`、`tap_text`、`open_app`）与 **安卓工具**（`android_*`，如 `android_ocr`、`android_tap_text`、`android_open_app`），并支持 `act(steps=[...])` 单次往返批量执行。

若需手动粘贴到其他客户端的 `mcp_config.json`（将 `D:\\LinkTouch` 替换为实际解压路径）：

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

### 方式 B：极速单行 CLI 命令（专为终端 Agent 优化）
无需拼多行 Python 脚本，直接单行命令即可读写屏幕与操控双端：
```bat
:: iPhone 单行极速命令
phone-harness.cmd ocr
phone-harness.cmd find 搜索
phone-harness.cmd open 淘宝
phone-harness.cmd tap-text 搜索
phone-harness.cmd scroll down

:: 安卓单行极速命令
android-harness.cmd ocr
android-harness.cmd open 微信
android-harness.cmd tap-text 通讯录
android-harness.cmd type 你好
```

### 方式 C：让 Agent 读取 `AGENTS.md` 调用 Python API
用 AI 编程工具打开本项目目录作为工作区，让 Agent 阅读 `AGENTS.md` 即可直接调用 `phone_harness.helpers` 或 `android_helpers`。

---

## 三、常见问题排查
- **安卓自检**：在终端运行 `android-harness.cmd doctor`
- **iPhone 自检**：在终端运行 `phone-harness.cmd doctor`
- **小米/Redmi 网页能看画面但点不动**：确认已在开发者选项开启 **USB 调试（安全设置）**，并重启一次手机。
- 详细操作说明请参阅 `docs/USER_GUIDE.md`。
