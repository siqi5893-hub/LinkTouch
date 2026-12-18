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

## 二、如何让 AI Agent 接入灵触（Antigravity / Cursor / Claude Code / Codex）

### 方式 A：直接让 Agent 读取本目录的 `AGENTS.md`（最简单、推荐）
1. 用你的 AI 编程工具（如 Antigravity、Cursor、Claude Code）打开解压后的 `灵触-LinkTouch` 文件夹作为工作区；
2. 告诉 Agent：**“请先阅读本目录的 `AGENTS.md`，然后帮我操控手机……”**
3. Agent 会自动调用 `phone_harness`（iPhone）或 `android_helpers`（安卓）完成读屏、点击、输入、打开 App 等操作。

### 方式 B：作为 MCP Server 接入（支持所有 MCP 客户端）
在你的 AI 客户端的 `mcp_config.json`（或 MCP 设置页）中添加以下配置（将 `D:\\LinkTouch` 替换为你实际解压的路径）：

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

保存并重启 AI 客户端后，Agent 即可直接获得手机感知与操控工具。

---

## 三、常见问题排查
- **安卓自检**：在终端运行 `android-harness.cmd doctor`
- **iPhone 自检**：在终端运行 `phone-harness.cmd doctor`
- **小米/Redmi 网页能看画面但点不动**：确认已在开发者选项开启 **USB 调试（安全设置）**，并重启一次手机。
- 详细操作说明请参阅 `docs/USER_GUIDE.md`。
