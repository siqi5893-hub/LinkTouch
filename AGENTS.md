# 灵触 LinkTouch 智能体操控指南（AGENTS.md）

本文件面向所有接入本机的 AI 智能体（如 dsh、Claude Code、Codex、Antigravity、Cursor 等），用于让你在 **30 秒内** 直接通过 USB 查看并操控当前连接的真实 iPhone。

---

## 1. 本机环境速览

- **项目目录**：`<安装目录>`
- **源码路径**：`<安装目录>\src`
- **Python 解释器**：统一使用 `py` 或 `py`
  > 注意：不要直接调用裸 `python`，本机 `PATH` 中的 `python` 可能命中微软商店占位程序。
- **实时投屏与中文控制台**：`http://127.0.0.1:8770`
- **WebDriverAgent (WDA) 端口**：`http://127.0.0.1:8100`（已通过 `pymobiledevice3` 仅绑定本地回环 `127.0.0.1`，局域网不可访问）
- **相册导出默认路径**：`<安装目录>\output\photos`（配置在 `.env` 的 `PHOTOS_DIR`）

---

## 2. 启动、诊断与关闭命令

```bat
:: 1. 检查连接与环境（遇到任何报错先跑这个，不要盲猜）
<安装目录>\phone-harness.cmd doctor

:: 2. 启动或重连手机隧道 + WDA 服务
<安装目录>\phone-harness.cmd up

:: 3. 启动网页实时控制台（含后台自动拉起服务）
<安装目录>\灵触 LinkTouch.cmd

:: 4. 彻底关闭服务并退出手机端 WDA（自动消除手机“自动化运行中”水印）
<安装目录>\关闭灵触 LinkTouch.cmd

:: 5. 免费 Apple ID 签名每 7 天过期一次，到期后修复触控
<安装目录>\phone-harness.cmd fix-input
```

---

## 3. 操控 iPhone 的两种标准方式

### 方式 A：PowerShell / 终端直接执行 Python 脚本（最通用、最快）

```powershell
@"
import sys, time
sys.path.insert(0, r'<安装目录>\src')
from phone_harness import helpers, device

# 1. 打开常用国产/系统应用（直接支持中文名、简称、英文别名、或任意已安装应用名）
helpers.open_app("淘宝")
helpers.wait_stable()

# 2. 读取当前屏幕真实无障碍 UI 树（返回精确 points 坐标）
for row in helpers.compact(helpers.ocr()):
    print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
"@ | py -
```

### 方式 B：作为 MCP Server 接入（适合支持 MCP 的客户端）

- **启动命令**：`py -m phone_harness mcp`
- **环境变量**：`PYTHONPATH=<安装目录>\src`

---

## 4. 核心 API 速查（`from phone_harness import helpers, device`）

### 4.1 感知与读屏
| 函数 | 说明 |
| :--- | :--- |
| `helpers.compact(helpers.ocr())` | **首选**。返回精简去重后的可见元素列表：`[{"text", "x", "y", "type"}]`，单位为 `points` |
| `helpers.ocr()` | 返回完整未精简的可见元素列表（含 `rect`），注意文本字段键名是 **`text`** |
| `helpers.find_text("关键词")` | 查找包含指定文字的元素并返回坐标 |
| `helpers.wait_for_text("关键词", timeout=10)` | 轮询等待目标文字出现并返回该元素 |
| `helpers.screenshot(r"<安装目录>\tmp\s.png")` | 仅在无文字图标/图片页面时截图查看（注意：截图是像素，不可直接传给 `tap`） |
| `helpers.screen_info()` | 返回屏幕 `points` 尺寸 `{"width", "height", "units": "points"}` |
| `helpers.current_app()` | 返回当前前台 App 信息（含 `bundleId`） |
| `device.list_apps()` | 秒查手机已安装的全部 App 列表及 `bundle_id` |

### 4.2 点击、滑动与输入
| 函数 | 说明 |
| :--- | :--- |
| `helpers.tap(x, y)` | 轻点 `(x, y)`（直接传 `ocr()` 返回的坐标） |
| `helpers.tap_text("按钮文字")` | 按可见文字定位并点击 |
| `helpers.long_press(x, y, seconds=1.0)` | 长按（唤出右键菜单或图标抖动模式） |
| `helpers.swipe(x1, y1, x2, y2, seconds=0.3)` | 原始物理滑动 |
| `helpers.drag(x1, y1, x2, y2)` | 平滑长按拖拽（适用于列表重新排序、主屏整理图标） |
| `helpers.back()` | iOS 左边缘右滑返回手势（自动适配屏幕尺寸） |
| `helpers.retry(fn, attempts=3)` | 针对 WDA 偶发断连的自动重试封装 |
| `helpers.scroll("down" \| "up" \| "left" \| "right")` | 语义化滚动屏幕（`"down"` 表示看下方更多内容） |
| `helpers.type_text("文本")` | 在当前焦点输入框光标处**追加**输入（需先点击输入框） |
| `helpers.set_field_text(field_row, "文本")` | **先清空再输入**并回读校验（输入框可能有草稿时务必用这个） |
| `helpers.get_clipboard()` / `helpers.set_clipboard("文本")` | 读写 iPhone 系统剪贴板 |

### 4.3 应用管理与导航
| 函数 | 说明 |
| :--- | :--- |
| `helpers.open_app("应用名", wait_seconds=5)` | 已内置 80 个常用应用 + 95 个中英/繁体/简称别名（如 `微信`、`淘宝`、`支付宝`、`京东`、`拼多多`、`抖音`、`小红书`、`美团`、`哔哩哔哩`/`b站`、`高德`、`12306`、`网易云`、`设置` 等），且自动忽略版本号匹配手机内所有已装应用 |
| `helpers.open_apps()` | 列出当前后台运行中的应用 `[{name, bundle_id, pid}]` |
| `helpers.close_app("应用名")` | 强制关闭指定应用 |
| `helpers.press_home()` / `helpers.goto_home_page(1)` | 返回主屏 / 精准翻到主屏第 1 页 |
| `helpers.wait_stable()` | 等待屏幕动画或页面加载稳定 |
| `helpers.send_message(contact, text)` / `helpers.read_messages(contact)` | 发送/读取 iOS“信息”对话（受发送审批门控保护） |

---

## 5. 必读避坑指南

1. **永远“先看后点”**：不要凭记忆猜按钮位置；先调用 `compact(ocr())` 读取真实 UI 树。
2. **坐标单位**：`ocr()`、`find_text()` 返回的是 **`points`**，直接传给 `tap(x, y)`；截图是 **`pixels`**（通常是 points 的 3 倍），不要拿截图像素直接点。
3. **字段名是 `text`**：`ocr()` 每条结果的文本键名是 `row["text"]`，不是 `name` 或 `label`。
4. **操作后留出缓冲**：点击跳转页面后，调用 `helpers.wait_stable()` 或 `time.sleep(1.5)` 再读屏。
5. **连接异常排查**：出现连接拒绝/超时时，先运行 `<安装目录>\phone-harness.cmd doctor` 查看具体哪一项 `FAIL`（常见原因：手机休眠需唤醒、未解锁、或 7 天免费签名到期）。

---

## 6. 安全红线（所有智能体必须遵守）

- **禁止绕过验证**：遇到**登录密码、短信验证码、滑块/图形人机验证（CAPTCHA）**时，必须暂停并提示用户手动在手机或 `http://127.0.0.1:8770` 页面完成。
- **敏感操作先确认**：涉及**支付、下单扣款、转账、删除重要数据、向外部联系人发送未确认消息**前，必须先停下来征得用户明确同意。
- **任务结束清理**：如果用户要求结束并取消手机端水印，请运行 `<安装目录>\关闭灵触 LinkTouch.cmd`。

---

## 7. 安卓手机操控（ADB + `uiautomator2`，同套 API）

本目录同时预置了安卓端操控模块 `<安装目录>\android\android_helpers.py`（底层基于本机已安装的 `adb` + `uiautomator2`），**与上方 iOS 的 `helpers` 函数名完全一致**，插上开启 **USB 调试** 的安卓手机即可直接接管（小米/OPPO/vivo 请同时开启“USB 调试（安全设置）”）。

### 7.1 安卓自检、网页控制台与快捷命令
- **安卓专属网页控制台**：`http://127.0.0.1:8771`（独立于 iOS 的 `8770`，自带安卓专属环境自检、实时投屏、右键返回、中文输入与一键启动国产 App）
```bat
:: 启动 / 关闭安卓专属网页控制台
<安装目录>\启动安卓控制台.cmd
<安装目录>\关闭安卓控制台.cmd

:: 诊断 ADB、uiautomator2 与安卓设备连接状态
<安装目录>\android-harness.cmd doctor

:: 查看当前屏幕控件 / 快速打开应用
<安装目录>\android-harness.cmd ocr
<安装目录>\android-harness.cmd open 微信
```

### 7.2 安卓操控脚本模板（PowerShell / 终端直接运行）
```powershell
@"
import sys
sys.path.insert(0, r'<安装目录>\android')
import android_helpers as ah

# 1. 打开常用国产应用（内置微信/淘宝/支付宝/京东/拼多多/抖音/小红书/B站/高德/美团等 50+ 包名与别名）
ah.open_app("淘宝")
ah.wait_stable()

# 2. 读取真实无障碍 UI 树（安卓坐标为真实像素 pixels，直接传给 tap 即可）
for row in ah.compact(ah.ocr()):
    print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
"@ | py -
```

### 7.3 安卓与 iOS 的两点差异提示
- **坐标单位**：安卓 `ocr()` 与 `screenshot()` 都是**真实像素（pixels）**，无需换算。
- **额外原生按键**：安卓支持直接调用 `ah.back()`（返回键）、`ah.press_home()`（主屏）、`ah.recent_apps()`（多任务），且 `ah.type_text("中文")` / `ah.set_field_text(...)` 原生支持中文输入。

