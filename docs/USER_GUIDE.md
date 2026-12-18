# 灵触 LinkTouch 使用手册（iPhone + 安卓双端）

> **项目根目录**：`<安装目录>`  
> **适用对象**：日常通过电脑实时投屏操控真机，或让 AI 智能体（Antigravity、Claude Code、Codex 等）通过 USB 自动化操控手机。

---

## 一、核心概念速览

| 平台 | 实时投屏网页控制台 | 底层通信方式 | 一键启动脚本 | 一键关闭脚本 |
| :--- | :--- | :--- | :--- | :--- |
| **iPhone (iOS)** | `http://127.0.0.1:8770` | `pymobiledevice3` 隧道 + WDA (`8100`) | `灵触 LinkTouch.cmd` | `关闭灵触 LinkTouch.cmd` |
| **安卓 (Android)** | `http://127.0.0.1:8771` | `ADB` + `uiautomator2` | `启动安卓控制台.cmd` | `关闭安卓控制台.cmd` |

> **注意**：`http://127.0.0.1:8100` 是 iPhone 的 WDA 底层接口，**不是**网页控制台；浏览器看画面请访问 `8770`（iPhone）或 `8771`（安卓）。

---

## 二、iPhone（iOS）使用指南

### 1. 连接前准备
- 使用数据线将 iPhone 连接到电脑，保持**亮屏并解锁**，首次连接在手机上点击**“信任此电脑”**。

### 2. 日常启动与关闭（推荐双击运行）
- **启动实时投屏网页控制台**：双击 `<安装目录>\灵触 LinkTouch.cmd`
  - 会自动拉起后台隧道与 WDA 服务。
  - 启动后在浏览器打开：`http://127.0.0.1:8770`
- **彻底关闭服务并消除手机水印**：双击 `<安装目录>\关闭灵触 LinkTouch.cmd`
  - 自动关闭后台服务并退出手机端 WDA，消除屏幕上的“自动化运行中”水印。

### 3. 命令行维护工具（`phone-harness.cmd`）
在终端或 PowerShell 中运行：

```bat
:: 1. 环境与连接自检（遇到报错先跑这个）
<安装目录>\phone-harness.cmd doctor

:: 2. 仅启动/重连底层隧道 + WDA 服务（不开网页）
<安装目录>\phone-harness.cmd up

:: 3. 免费 Apple ID 签名每 7 天过期一次，到期后修复触控
<安装目录>\phone-harness.cmd fix-input
```

---

## 三、安卓手机（Android）使用指南

### 1. 手机端首次设置（必看）
1. 打开手机 **设置 → 关于手机**，连续点击版本号（小米/Redmi 为 **OS 版本**）开启**开发者选项**。
2. 进入 **开发者选项**，打开 **USB 调试**。
3. **小米 / Redmi / OPPO / vivo 手机必须额外开启**：
   - 找到 **USB 调试（安全设置）**（下方说明通常为“允许通过 USB 调试修改权限或模拟点击”）并打开。
   - **重要**：小米/澎湃 OS 开启该开关后，如果网页能看画面但点不动，请**关闭再重开“USB 调试”总开关**，或**重启一次手机**让权限生效。

### 2. 日常启动与关闭（推荐双击运行）
- **启动安卓实时投屏控制台**：双击 `<安装目录>\启动安卓控制台.cmd`
  - 启动后在浏览器打开：`http://127.0.0.1:8771`
  - 支持鼠标左键点击、拖拽滑动、右键返回、中文输入、一键打开常用国产 App。
- **关闭安卓控制台**：双击 `<安装目录>\关闭安卓控制台.cmd`

### 3. 无线调试（拔掉数据线也能用）
手机与电脑连接**同一个 Wi-Fi** 后，双击 `<安装目录>\安卓无线连接.cmd`：
- **模式 1（最省事）**：先插一次 USB 线 → 选 `[1]` 插线一键转无线 → 提示成功后**直接拔掉数据线**，即可继续使用 `http://127.0.0.1:8771` 投屏和操控（手机重启前一直有效）。
- **模式 2（全程不插线，Android 11+）**：在手机开发者选项中开启**无线调试** → 选 `[2]` 输入配对 IP:端口和 6 位配对码即可完成无线连接。

### 4. 命令行工具（`android-harness.cmd`）

```bat
:: 1. 自检 ADB、uiautomator2 与设备连接状态
<安装目录>\android-harness.cmd doctor

:: 2. 一键将已插线的安卓手机转为无线调试（Wi-Fi ADB）
<安装目录>\android-harness.cmd wifi

:: 3. Android 11+ 纯无线配对与连接
<安装目录>\android-harness.cmd wifi-pair 192.168.1.100:37123 123456
<安装目录>\android-harness.cmd wifi-connect 192.168.1.100:41234

:: 4. 断开无线连接
<安装目录>\android-harness.cmd wifi-disconnect

:: 5. 查看当前屏幕所有可见文字与坐标 / 快速打开应用
<安装目录>\android-harness.cmd ocr
<安装目录>\android-harness.cmd open 微信
```

---

## 四、用 Python 脚本或 AI 操控手机

> **Python 命令注意**：本机请统一使用 `py`（或 `py`），不要使用裸 `python`。

### 1. iPhone 脚本示例
```powershell
@"
import sys
sys.path.insert(0, r'<安装目录>\src')
from phone_harness import helpers

helpers.open_app("设置")
helpers.wait_stable()

# 读取屏幕文字与 points 坐标
for row in helpers.compact(helpers.ocr()):
    print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
"@ | py -
```

### 2. 安卓脚本示例
```powershell
@"
import sys
sys.path.insert(0, r'<安装目录>\android')
import android_helpers as ah

ah.open_app("设置")
ah.wait_stable()

# 读取屏幕文字与真实像素坐标
for row in ah.compact(ah.ocr()):
    print(f"{row['text']!r} ({row['x']}, {row['y']}) [{row['type']}]")
"@ | py -
```

### 3. 常用核心 API（iOS 与安卓函数名通用）

| 类别 | 函数 | 说明 |
| :--- | :--- | :--- |
| **读屏感知** | `compact(ocr())` | 获取去重后的屏幕文字与坐标列表（`text`, `x`, `y`, `type`） |
| | `find_text("关键词")` | 查找包含指定文字的元素坐标 |
| | `wait_for_text("关键词", timeout=10)` | 等待指定文字出现 |
| | `screenshot(r"路径.png")` | 截取当前屏幕画面 |
| **点击滑动** | `tap(x, y)` / `tap_text("文字")` | 按坐标点击 / 按文字点击 |
| | `long_press(x, y, seconds=1.0)` | 长按 |
| | `swipe(x1, y1, x2, y2)` / `scroll("down")` | 滑动 / 语义化滚屏（`down`/`up`/`left`/`right`） |
| | `back()` / `press_home()` | 返回上一页 / 回到桌面 |
| **文本输入** | `type_text("文本")` | 在当前焦点输入框输入内容（安卓原生支持中文） |
| | `set_field_text(row, "文本")` | 清空输入框后重新输入并校验 |
| **应用管理** | `open_app("应用名")` | 打开应用（内置 80+ 常用应用及中文简称） |
| | `close_app("应用名")` | 强退应用 |
| | `wait_stable()` | 等待页面动画加载稳定 |

### 4. 作为 MCP Server 接入 AI 客户端
- **启动命令**：`py -m phone_harness mcp`
- **环境变量**：`PYTHONPATH=<安装目录>\src`

---

## 五、常见问题排查

1. **浏览器打不开 `127.0.0.1:8100`**
   - `8100` 是 WDA 内部接口不是网页。请打开 `http://127.0.0.1:8770`（iPhone）或 `http://127.0.0.1:8771`（安卓）。
2. **安卓能看到画面，但点击没反应（只多任务键有效）**
   - 原因：系统拦截了 `INJECT_EVENTS` 权限。
   - 解决：确认已开启 **USB 调试（安全设置）**，然后**关闭再重开 USB 调试**或**重启手机**。
3. **iPhone 提示签名过期（`input signature expired`）**
   - 免费 Apple ID 签名有效期为 7 天，运行 `<安装目录>\phone-harness.cmd fix-input` 按提示用 Sideloadly 重新签名即可。
4. **任何连接异常**
   - iPhone 先跑：`<安装目录>\phone-harness.cmd doctor`
   - 安卓先跑：`<安装目录>\android-harness.cmd doctor`
   - 根据输出中标记为 `[FAIL]` 的条目修复即可。
