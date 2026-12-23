# 更新日志 / Changelog

All notable changes to **LinkTouch (灵触)** will be documented in this file.

---

## [v1.5.0] - 2026-12-23

### ✨ 新功能与稳定性重大升级 / Added & Improved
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

## [v1.4.1] - 2026-12-22

### ⚡ 性能与稳定性大幅升级 / Performance & Reliability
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

## [v1.4.0] - 2026-12-21

### ✨ 新功能 / Added
- **操作记忆（Operation Memory）**：新增 `src/phone_harness/engine.py`（SQLite 零外部依赖），自动记录成功点击的 `(平台, 应用包名, 控件文本) → (坐标, 类型, 命中次数)`。
- **自动纠错（Auto-Correction）**：新增双端 `smart_tap` / `android_smart_tap` 工具与 `phone-harness.cmd smart-tap` 命令；优先复用记忆坐标提速，若 App 更新导致按钮移位（点击后页面无变化），自动重新拉取 UI 树识别新坐标并刷新记忆。
- **技能学习与回放（Skill Learning）**：新增 `save_skill`、`list_skills`、`run_skill`（及 CLI `skills` / `skill-run`），可将成功执行的连续动作保存为支持 `{param}` 参数替换的 JSON 技能一键回放。
- **性能统计（Performance Stats）**：新增 `engine_stats` 与 `phone-harness.cmd stats`，自动统计各工具调用次数、成功率、平均/最大耗时（ms）、自动纠错次数与 Top 失败原因。
- **双端 MCP 升级至 58 个原生工具**：全面整合上述 4 大智能引擎能力至统一 MCP Server。

---

## [v1.3.1] - 2026-12-21

### 🛠 优化与修复 / Fixed
- **修复重复弹出网页标签**：移除 `LinkTouch.exe` 启动器中重复的 `webbrowser.open()` 调用，点击启动按钮后仅由底层服务打开一次浏览器标签页。
- **统一网页标签页品牌名**：将 iPhone（`8770`）与安卓（`8771`）网页控制台标签页标题及页面抬头全部统一为 **灵触 LinkTouch**。

---

## [v1.3.0] - 2026-12-21

### ✨ 新功能 / Added
- **带专属图标的 Windows 图形启动器（`LinkTouch.exe`）**：新增深色桌面图形控制台（`scripts/launcher_gui.py`）及多尺寸专属图标 `assets/linktouch.ico`，一键整合 iPhone/安卓投屏启停、环境自检、修复 7 天签名、安卓无线调试、一键装依赖与一键注册双端 MCP，彻底告别翻找多个 `.cmd` 脚本。
- **开箱即用 Release 懒人包**：GitHub Releases 直接提供预编译 `LinkTouch-v1.3.0-Windows.zip`（含 `LinkTouch.exe`）与独立 `LinkTouch.exe` 下载附件。

---

## [v1.2.0] - 2026-12-21

### ✨ 新功能 / Added
- **双端统一 MCP Server（iOS + Android 共 51 个原生工具）**：在 `phone_harness.mcp_server` 中并入完整的 `android_*` 原生工具集（`android_ocr`、`android_tap`、`android_tap_text`、`android_type_text`、`android_open_app`、`android_screenshot` 等 20 个工具），并支持通过 `act()` 单次往返批量执行双端动作。
- **一键注册 MCP 脚本（`register-mcp.cmd`）**：自动生成项目 `.mcp.json` 并一键将 `linktouch` MCP Server 注册进本机已安装的 **OpenAI Codex CLI**、**Claude Code** 和 **Cursor**，让 Agent 直接走毫秒级底层无障碍树控制而非慢速桌面鼠标 Computer Use。
- **iOS 与安卓单行极速 CLI 命令**：为 `phone-harness.cmd` 与 `android-harness.cmd` 补齐对齐的单行原子命令（`ocr`、`find`、`app`、`open`、`close`、`tap`、`tap-text`、`long-press`、`swipe`、`scroll`、`back`、`home`、`type`、`clip-get`、`clip-set`、`shot`），方便终端 Agent 单行直调。

---

## [v1.1.2] - 2026-12-18

### 🛠 优化与文档 / Improved & Docs
- **剪贴板免弹窗设置提醒**：在 iPhone 网页控制台剪贴板同步栏及 `SETUP_AND_AGENT.md` 中新增提示——建议在 iPhone **设置 → WebDriverAgentRunner → 从其他 App 粘贴** 改为 **「允许」**，避免 iOS 系统重复弹出粘贴询问框。

---

## [v1.1.0] - 2026-12-18

### ✨ 新功能 / Added
- **iPhone 单向剪贴板一键同步（手机 → 电脑）**：在 `8770` 网页控制台新增「📋 一键同步剪贴板（手机→电脑）」按钮，按需读取 iPhone 剪贴板并直接写入电脑系统剪贴板，支持直接 `Ctrl+V` 粘贴，避免后台轮询切屏打扰。

### 📝 文档完善 / Docs
- **补全 iPhone (Windows) 首次完整配置指南**：在 `SETUP_AND_AGENT.md` 中补充 iTunes 驱动、Node.js + `go-ios`、Sideloadly 签名安装 WDA、iPhone 开启开发者模式、信任开发者证书及 7 天续签完整 7 步流程。

---

## [v1.0.0] - 2026-12-18

### ✨ 新功能 / Added
- **iOS + Android 双端真机实时投屏与操控**：内置 iPhone 网页控制台（`http://127.0.0.1:8770`）与安卓网页控制台（`http://127.0.0.1:8771`）。
- **iPhone 无限自动刷视频**：在 `8770` 网页控制台新增「▶ 自动刷视频」开关，支持自定义随机停留区间，按暂停、网页操控或手机切换前台应用时自动退出循环。
- **安卓 Wi-Fi 无线调试**：新增 `android-wifi.cmd` 与无线连接命令，支持“插线一键转无线”与 Android 11+ 配对码纯无线连接，自动兼容 USB / Wi-Fi 切换。
- **一键安装与 AI Agent / MCP 接入**：新增 `setup.cmd` 一键安装依赖脚本，以及 `SETUP_AND_AGENT.md`、`AGENTS.md` 与 `docs/USER_GUIDE.md` 完整指南。

### 🛠 优化与修复 / Changed & Fixed
- **防重复弹窗**：iPhone 网页控制台环境自检弹窗关闭一次后通过 `localStorage` 记住状态，刷新不再重复弹出（全部通过后自动重置）。
- **纯英文脚本命名**：全部 `.cmd` 启停脚本与文档统一采用 ASCII 英文命名，避免非中文系统或终端路径编码报错。
- **标准中英双语文档**：`README.md` 升级为标准开源中英双语格式，并完成全量隐私脱敏审计。
