# 更新日志 / Changelog

All notable changes to **LinkTouch (灵触)** are documented in this file.  
本文件记录 **灵触（LinkTouch）** 各版本的重要功能更新、性能优化与问题修复。

[简体中文](#简体中文) · [English](#english)

---

<a id="简体中文"></a>

## 简体中文

### [v1.5.0] - 2026-12-23

#### ✨ 新功能与稳定性重大升级
- **本机离线截图 OCR 与画布感知（`vision.py`）**：
  - 新增 `screen_texts(crop=..., min_conf=...)`（基于 `rapidocr-onnxruntime`，纯本机推理、零云端），解决小游戏/Canvas/广告页无障碍树只返回 3 行的盲区；自动将像素坐标换算为 iPhone `points`（安卓 `pixels`），相比发大图给模型节省 **80%~90% tokens**。
  - 新增 `wait_for_screen_text(pattern, vanish=...)`，支持等待倒计时/提示文字出现或消失（如 `vanish=True` 等广告倒计时结束）。
- **界面层级与广告识别（`classify_screen()`）**：自动识别当前最上层属于 `game_or_app` / `popup_dialog` / `ad_video` / `ad_confirm` / `ad_reward_done` / `landing_page`，直接返回 `is_ad`、`has_popup`、`safe_to_tap_content`、`countdown_sec`、`luminance` 与关闭候选按钮，不再依赖 `current_app()` 的单一宿主包名盲猜。
- **通用弹窗/广告关闭（`close_topmost()` / `close_stack()`）**：融合 OCR 文字匹配与 OpenCV 视觉 `×` 检测（弹窗右上角优先排序），一键逐层弹出叠加弹窗。
- **WDA 半卡死（`half-wedged`）自动侦测与自愈（`wda_client.py` / `admin.py`）**：
  - `link_state(probe_session=True)` 新增 `GET /session/{id}/orientation` 短超时探针，准确区分 `up` / `half-wedged` / `wedged` / `down`；
  - `admin.up()` 检测到 `half-wedged`（`/status` 200 但会话挂死）时自动执行 `down()` + 重新拉起，不再误报 `"Already up"`；
  - 移除误导性的 `"TikTok"` 超时报错文案。
- **前台 App 记录与一键拉回（`admin.py` / `run.py`）**：`_unwedge()` 与半卡死重启前尽力保存当前前台 bundle ID 至 `.state/last_foreground_app`，新增 `phone-harness.cmd relaunch` 一键拉回原 App。
- **CLI 与 MCP 升级至 65 个原生工具**：新增 `screen_texts`、`wait_for_screen_text`、`classify_screen`、`close_topmost` MCP 工具及 `vision-ocr`、`layer`、`close-top`、`relaunch` CLI 命令。

---

### [v1.4.1] - 2026-12-22

#### ⚡ 性能与稳定性大幅升级
- **iPhone 读屏提速 5x ~ 17x（`wda_client.py`）**：`source()` 切换为 WDA 极速 XML 接口（排除高开销 XCTest 属性 `visible,accessible,enabled,index,traits`）+ C 加速 `ElementTree` 屏幕边界过滤，实测 iPhone 主屏 `ocr()` 从 `~5900 ms` 降至 **`344 ms`**，抖音聊天页从 `2252 ms` 降至 **`427 ms`**（异常时自动回退 JSON）。
- **操作记忆引擎 v2（`engine.py`）**：
  - 修复 Windows 下 SQLite 连接未显式 `close()` 导致的句柄占用问题；
  - 新增 `page_ctx` 页面上下文隔离（安卓自动绑定 `activity`，同名按钮不再互相覆盖）+ 旧库无损自动迁移；
  - 新增 30 天 TTL 过期淘汰、`forget_element()` / `clear_memory()` 清理接口与 `engine_memory_clear` MCP 工具；
  - `smart_tap` 去掉点击前多余 `ocr()`，前台 App/Activity 切换时实现 **0 次 OCR**（实测提速 **4.9x ~ 7.6x**），且普通 `tap_text()` 自动被动积累记忆。
- **单链极速连点 `tap_batch()` & 超时自愈（`helpers.py` / `android_helpers.py`）**：
  - 新增 iOS 单次 W3C `/actions` 指针链连点 `tap_batch()` 与安卓对称实现，并暴露为 MCP 工具 `tap_batch` / `android_tap_batch`（MCP 原生工具增至 **61 个**）；
  - `open_app()` 新增超时自动回主屏重试兜底，解决高德地图等持续动画 App 阻塞 WDA 的问题；
  - `android-harness.cmd` 补齐 `smart-tap [--fast]`、`memory`、`memory-clear`、`stats`、`skills` 对称 CLI。
- **网页控制台投屏优化（`viewer.html`）**：MJPEG 重连增加时间戳防缓存（`/?t=...`），截图兜底轮询从 `900 ms` 提速至 `350 ms`，断流时展示清晰提示。

---

### [v1.4.0] - 2026-12-21

#### ✨ 新功能
- **操作记忆（Operation Memory）**：新增 `src/phone_harness/engine.py`（SQLite 零外部依赖），自动记录成功点击的 `(平台, 应用包名, 控件文本) → (坐标, 类型, 命中次数)`。
- **自动纠错（Auto-Correction）**：新增双端 `smart_tap` / `android_smart_tap` 工具与 `phone-harness.cmd smart-tap` 命令；优先复用记忆坐标提速，若 App 更新导致按钮移位（点击后页面无变化），自动重新拉取 UI 树识别新坐标并刷新记忆。
- **技能学习与回放（Skill Learning）**：新增 `save_skill`、`list_skills`、`run_skill`（及 CLI `skills` / `skill-run`），可将成功执行的连续动作保存为支持 `{param}` 参数替换的 JSON 技能一键回放。
- **性能统计（Performance Stats）**：新增 `engine_stats` 与 `phone-harness.cmd stats`，自动统计各工具调用次数、成功率、平均/最大耗时（ms）、自动纠错次数与 Top 失败原因。
- **双端 MCP 升级至 58 个原生工具**：全面整合上述 4 大智能引擎能力至统一 MCP Server。

---

### [v1.3.1] - 2026-12-21

#### 🛠 优化与修复
- **修复重复弹出网页标签**：移除 `LinkTouch.exe` 启动器中重复的 `webbrowser.open()` 调用，点击启动按钮后仅由底层服务打开一次浏览器标签页。
- **统一网页标签页品牌名**：将 iPhone（`8770`）与安卓（`8771`）网页控制台标签页标题及页面抬头全部统一为 **灵触 LinkTouch**。

---

### [v1.3.0] - 2026-12-21

#### ✨ 新功能
- **带专属图标的 Windows 图形启动器（`LinkTouch.exe`）**：新增深色桌面图形控制台（`scripts/launcher_gui.py`）及多尺寸专属图标 `assets/linktouch.ico`，一键整合 iPhone/安卓投屏启停、环境自检、修复 7 天签名、安卓无线调试、一键装依赖与一键注册双端 MCP，彻底告别翻找多个 `.cmd` 脚本。
- **开箱即用 Release 懒人包**：GitHub Releases 直接提供预编译 `LinkTouch-v1.3.0-Windows.zip`（含 `LinkTouch.exe`）与独立 `LinkTouch.exe` 下载附件。

---

### [v1.2.0] - 2026-12-21

#### ✨ 新功能
- **双端统一 MCP Server（iOS + Android 共 51 个原生工具）**：在 `phone_harness.mcp_server` 中并入完整的 `android_*` 原生工具集（`android_ocr`、`android_tap`、`android_tap_text`、`android_type_text`、`android_open_app`、`android_screenshot` 等 20 个工具），并支持通过 `act()` 单次往返批量执行双端动作。
- **一键注册 MCP 脚本（`register-mcp.cmd`）**：自动生成项目 `.mcp.json` 并一键将 `linktouch` MCP Server 注册进本机已安装的 **OpenAI Codex CLI**、**Claude Code** 和 **Cursor**，让 Agent 直接走毫秒级底层无障碍树控制而非慢速桌面鼠标 Computer Use。
- **iOS 与安卓单行极速 CLI 命令**：为 `phone-harness.cmd` 与 `android-harness.cmd` 补齐对齐的单行原子命令（`ocr`、`find`、`app`、`open`、`close`、`tap`、`tap-text`、`long-press`、`swipe`、`scroll`、`back`、`home`、`type`、`clip-get`、`clip-set`、`shot`），方便终端 Agent 单行直调。

---

### [v1.1.2] - 2026-12-18

#### 🛠 优化与文档
- **剪贴板免弹窗设置提醒**：在 iPhone 网页控制台剪贴板同步栏及 `SETUP_AND_AGENT.md` 中新增提示——建议在 iPhone **设置 → WebDriverAgentRunner → 从其他 App 粘贴** 改为 **「允许」**，避免 iOS 系统重复弹出粘贴询问框。

---

### [v1.1.0] - 2026-12-18

#### ✨ 新功能
- **iPhone 单向剪贴板一键同步（手机 → 电脑）**：在 `8770` 网页控制台新增「📋 一键同步剪贴板（手机→电脑）」按钮，按需读取 iPhone 剪贴板并直接写入电脑系统剪贴板，支持直接 `Ctrl+V` 粘贴，避免后台轮询切屏打扰。

#### 📝 文档完善
- **补全 iPhone (Windows) 首次完整配置指南**：在 `SETUP_AND_AGENT.md` 中补充 iTunes 驱动、Node.js + `go-ios`、Sideloadly 签名安装 WDA、iPhone 开启开发者模式、信任开发者证书及 7 天续签完整 7 步流程。

---

### [v1.0.0] - 2026-12-18

#### ✨ 新功能
- **iOS + Android 双端真机实时投屏与操控**：内置 iPhone 网页控制台（`http://127.0.0.1:8770`）与安卓网页控制台（`http://127.0.0.1:8771`）。
- **iPhone 无限自动刷视频**：在 `8770` 网页控制台新增「▶ 自动刷视频」开关，支持自定义随机停留区间，按暂停、网页操控或手机切换前台应用时自动退出循环。
- **安卓 Wi-Fi 无线调试**：新增 `android-wifi.cmd` 与无线连接命令，支持“插线一键转无线”与 Android 11+ 配对码纯无线连接，自动兼容 USB / Wi-Fi 切换。
- **一键安装与 AI Agent / MCP 接入**：新增 `setup.cmd` 一键安装依赖脚本，以及 `SETUP_AND_AGENT.md`、`AGENTS.md` 与 `docs/USER_GUIDE.md` 完整指南。

#### 🛠 优化与修复
- **防重复弹窗**：iPhone 网页控制台环境自检弹窗关闭一次后通过 `localStorage` 记住状态，刷新不再重复弹出（全部通过后自动重置）。
- **纯英文脚本命名**：全部 `.cmd` 启停脚本与文档统一采用 ASCII 英文命名，避免非中文系统或终端路径编码报错。
- **标准中英双语文档**：`README.md` 升级为标准开源中英双语格式，并完成全量隐私脱敏审计。

---

<a id="english"></a>

## English

### [v1.5.0] - 2026-12-23

#### ✨ Added & Improved
- **Local Offline Screenshot OCR & Canvas Perception (`vision.py`)**:
  - Added `screen_texts(crop=..., min_conf=...)` powered by `rapidocr-onnxruntime` (pure local ONNX inference, zero cloud calls), solving accessibility-tree blind spots in mini-games, canvas UIs, and ads where the UI tree returns only a few lines. Automatically converts pixel coordinates to iPhone `points` (or Android `pixels`), cutting token usage by **80%–90%** compared to sending full screenshots to LLMs.
  - Added `wait_for_screen_text(pattern, vanish=...)` to wait until countdown or status text appears or disappears (e.g., `vanish=True` for ad countdown completion).
- **UI Layer & Ad Classification (`classify_screen()`)**: Automatically classifies the topmost layer as `game_or_app`, `popup_dialog`, `ad_video`, `ad_confirm`, `ad_reward_done`, or `landing_page`, returning `is_ad`, `has_popup`, `safe_to_tap_content`, `countdown_sec`, `luminance`, and candidate close buttons instead of guessing from `current_app()` alone.
- **Generic Popup / Ad Closer (`close_topmost()` / `close_stack()`)**: Combines OCR text matching with OpenCV visual `×` detection (prioritizing top-right modal corners) to dismiss stacked popups and ads layer by layer.
- **WDA Half-Wedged Auto-Detection & Self-Healing (`wda_client.py` / `admin.py`)**:
  - `link_state(probe_session=True)` adds a short-timeout `GET /session/{id}/orientation` probe to accurately distinguish `up`, `half-wedged`, `wedged`, and `down`.
  - `admin.up()` automatically runs `down()` and restarts WDA when `half-wedged` (`/status` returns 200 while the session is hung) instead of falsely reporting `"Already up"`.
  - Removed misleading `"TikTok"` timeout error messages.
- **Foreground App Restore (`admin.py` / `run.py`)**: Saves the foreground bundle ID to `.state/last_foreground_app` before `_unwedge()` or half-wedged recovery, and adds `phone-harness.cmd relaunch` to restore the previous app in one command.
- **65 Native MCP Tools & Expanded CLI**: Added `screen_texts`, `wait_for_screen_text`, `classify_screen`, and `close_topmost` MCP tools, along with `vision-ocr`, `layer`, `close-top`, and `relaunch` CLI commands.

---

### [v1.4.1] - 2026-12-22

#### ⚡ Performance & Reliability
- **5x–17x Faster iPhone Screen Reading (`wda_client.py`)**: Switched `source()` to WDA's fast XML endpoint (excluding expensive XCTest attributes `visible,accessible,enabled,index,traits`) with C-accelerated `ElementTree` screen-bounds filtering. Measured iPhone home-screen `ocr()` dropped from `~5900 ms` to **`344 ms`**, and Douyin chat dropped from `2252 ms` to **`427 ms`** (with automatic JSON fallback on error).
- **Operation Memory Engine v2 (`engine.py`)**:
  - Fixed Windows SQLite file-handle leaks caused by unclosed connections.
  - Added `page_ctx` page-context isolation (automatically binds Android `activity` so identically named buttons no longer overwrite each other) with lossless schema migration.
  - Added 30-day TTL expiration, `forget_element()` / `clear_memory()` APIs, and the `engine_memory_clear` MCP tool.
  - Removed redundant pre-tap `ocr()` in `smart_tap`, achieving **0-OCR** taps across foreground app/activity switches (**4.9x–7.6x** faster), while standard `tap_text()` passively builds memory.
- **Single-Chain Rapid Tapping `tap_batch()` & Timeout Self-Healing (`helpers.py` / `android_helpers.py`)**:
  - Added iOS single-request W3C `/actions` pointer-chain `tap_batch()` and its Android counterpart, exposed as `tap_batch` / `android_tap_batch` MCP tools (expanding native MCP tools to **61**).
  - Added automatic home-screen retry fallback on `open_app()` timeout to recover from continuously animating apps (e.g., Amap) blocking WDA.
  - Added symmetric CLI commands (`smart-tap [--fast]`, `memory`, `memory-clear`, `stats`, `skills`) to `android-harness.cmd`.
- **Web Viewer Streaming Optimization (`viewer.html`)**: Added cache-busting timestamps (`/?t=...`) on MJPEG reconnects, sped up fallback screenshot polling from `900 ms` to `350 ms`, and displayed clearer disconnect prompts.

---

### [v1.4.0] - 2026-12-21

#### ✨ Added
- **Operation Memory**: Added `src/phone_harness/engine.py` (zero-dependency SQLite) to automatically record successful `(platform, bundle/package, label) → (coords, type, hit_count)` mappings.
- **Auto-Correction**: Added `smart_tap` / `android_smart_tap` and `phone-harness.cmd smart-tap`, reusing memorized coordinates for speed and automatically re-reading the UI tree to update coordinates when an app update shifts a button (detected via unchanged screen state).
- **Skill Learning & Replay**: Added `save_skill`, `list_skills`, and `run_skill` (plus CLI `skills` / `skill-run`) to save multi-step flows as reusable JSON skills with `{param}` substitution.
- **Performance Stats**: Added `engine_stats` and `phone-harness.cmd stats` to track call counts, success rates, average/max latency (ms), auto-corrections, and top failure reasons.
- **58 Native Dual-Platform MCP Tools**: Exposed all four intelligence-engine capabilities through the unified MCP server.

---

### [v1.3.1] - 2026-12-21

#### 🛠 Fixed
- **Fixed Duplicate Browser Tabs**: Removed redundant `webbrowser.open()` calls from `LinkTouch.exe` so launching a console opens the browser tab only once.
- **Unified Web Console Branding**: Standardized page titles and headers for both the iPhone (`8770`) and Android (`8771`) web consoles to **灵触 LinkTouch**.

---

### [v1.3.0] - 2026-12-21

#### ✨ Added
- **Windows Desktop GUI Launcher (`LinkTouch.exe`)**: Added a dark-themed desktop control center (`scripts/launcher_gui.py`) with a custom multi-resolution icon (`assets/linktouch.ico`), consolidating iPhone/Android viewer start/stop, diagnostics, 7-day WDA re-signing, Wi-Fi ADB, dependency setup, and MCP registration in one window.
- **Ready-to-Use Release Packages**: Published prebuilt `LinkTouch-v1.3.0-Windows.zip` (with `LinkTouch.exe`) and standalone `LinkTouch.exe` on GitHub Releases.

---

### [v1.2.0] - 2026-12-21

#### ✨ Added
- **Unified Dual-Platform MCP Server (51 Native iOS + Android Tools)**: Integrated 20 `android_*` tools (`android_ocr`, `android_tap`, `android_tap_text`, `android_type_text`, `android_open_app`, `android_screenshot`, etc.) into `phone_harness.mcp_server`, with single-roundtrip batch execution via `act()`.
- **One-Click MCP Registration (`register-mcp.cmd`)**: Automatically generates project `.mcp.json` and registers the `linktouch` MCP server with **OpenAI Codex CLI**, **Claude Code**, and **Cursor**, enabling millisecond native accessibility-tree control instead of slow desktop Computer Use.
- **Aligned Single-Line CLI Commands**: Added consistent single-line atomic commands (`ocr`, `find`, `app`, `open`, `close`, `tap`, `tap-text`, `long-press`, `swipe`, `scroll`, `back`, `home`, `type`, `clip-get`, `clip-set`, `shot`) to both `phone-harness.cmd` and `android-harness.cmd`.

---

### [v1.1.2] - 2026-12-18

#### 🛠 Improved & Docs
- **Prompt-Free Clipboard Sync Guidance**: Added tips in the iPhone web console clipboard bar and `SETUP_AND_AGENT.md` recommending **Settings → WebDriverAgentRunner → Paste from Other Apps → Allow** to suppress repeated iOS paste confirmation prompts.

---

### [v1.1.0] - 2026-12-18

#### ✨ Added
- **One-Click iPhone-to-PC Clipboard Sync**: Added a one-way clipboard sync button in the `8770` web console to fetch the iPhone clipboard on demand and copy it directly into the Windows clipboard without disruptive background polling.

#### 📝 Docs
- **Complete Windows iPhone First-Time Setup Guide**: Documented the full 7-step setup workflow in `SETUP_AND_AGENT.md` covering iTunes drivers, Node.js + `go-ios`, Sideloadly WDA signing, iPhone Developer Mode, certificate trust, and 7-day re-signing.

---

### [v1.0.0] - 2026-12-18

#### ✨ Added
- **Dual-Platform Real-Device Live Viewers & Control**: Built-in local web consoles for iPhone (`http://127.0.0.1:8770`) and Android (`http://127.0.0.1:8771`).
- **iPhone Infinite Auto-Swipe**: Added an auto-swipe toggle in the `8770` web console with configurable random dwell intervals, automatically pausing on manual interaction, pause click, or foreground app change.
- **Android Wi-Fi ADB Debugging**: Added `android-wifi.cmd` supporting one-click USB-to-Wi-Fi switching and Android 11+ wireless pairing with seamless USB/Wi-Fi fallback.
- **One-Click Setup & Agent Guides**: Added `setup.cmd`, `SETUP_AND_AGENT.md`, `AGENTS.md`, and `docs/USER_GUIDE.md`.

#### 🛠 Changed & Fixed
- **Non-Intrusive Diagnostics Modal**: Persisted doctor modal dismissal in `localStorage` so it does not re-open on every refresh (resets automatically once all checks pass).
- **ASCII Script Naming**: Standardized all `.cmd` scripts and documentation filenames to ASCII English to prevent encoding issues on non-Chinese systems.
- **Bilingual Documentation & Privacy Audit**: Upgraded `README.md` to standard Chinese/English bilingual open-source format and completed a full privacy sanitization audit.
