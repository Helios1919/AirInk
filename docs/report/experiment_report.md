# 1 引言

## 1.1 项目背景

笔记本与台式机的摄像头已经非常普及，而 MediaPipe 等轻量视觉管线可以在普通 CPU 上实时输出手部 21 个关键点。这降低了“隔空交互”的硬件门槛：不需要深度相机、不需要额外传感器，也不需要训练新的检测模型。

与此同时，现有的“手势鼠标”项目大多停留在“能移动、能点击”的演示层面。真正放到桌面环境使用时，会暴露出一组工程问题：捏合阈值单一导致误触；手一直举着导致疲劳；用户看不到系统识别到了什么；缺少“落笔/抬笔/笔压”的连续输入语义；参数固定，换一台摄像头、换一个显示缩放比就要重新调参；更缺少对误触率、延迟等指标的系统评测。

本项目 AirInk 隔空绘控试图回答一个更具体的问题：**能不能在 Windows 上增加一层可校准、防误触、可暂停、能写能画的空中输入层，而不是再做一个只会移动光标的 Demo？**

## 1.2 问题定义

我们把问题拆成六个可验证的子问题：

1. **感知**：摄像头画面中的手部 21 点关键点能否稳定提取，并转换为与手部大小无关的几何特征；
2. **防误触**：如何用滞回、连续帧确认、位移/时长阈值与冷却时间，把“自然活动”与“有意动作”区分开；
3. **连续输入**：鼠标的“点击/拖拽”与绘画的“落笔/抬笔/笔压”如何在同一个手势引擎中表达，避免状态语义互相污染；
4. **可校准**：如何把摄像头归一化坐标映射到屏幕物理像素，并在 125%/150%/200% DPI 缩放与多显示器场景下保持坐标一致；
5. **可反馈**：如何把“识别状态、确认进度、笔压、暂停原因”显式反馈给用户，并在最短时间内提供安全退出手段；
6. **可验证**：如何在没有实体手势/摄像头的环境下复现状态机行为，并用自动化测试和量化指标说明系统是否可靠。

## 1.3 建设目标

项目采用分级目标：P0 为必须完成，P1 为时间允许的增强，P2 为实验性加分项。

- P0：Windows 桌面应用（主界面 + 悬浮 HUD + 托盘 + 首次使用向导）；鼠标模式 6 类动作；绘画模式（外部软件 + 自有画板）；五点校准、One Euro 平滑、阈值可调、按前景应用 Profile 自动切换；张开手掌暂停与全局热键急停；手部丢失保护；YAML 配置持久化；日志与诊断；PyInstaller 打包。
- P1：横向滚动、外部软件笔刷快捷映射、多显示器与 DPI 变化检测、相对模式、用户自定义映射、手势速查卡与练习模式、画中画、统计面板等。
- P2：实验性原生 PEN 注入、自定义手势学习、双手支持、语音确认、停留点击无障碍模式、中英双语与开机自启。

## 1.4 范围边界

本项目不训练新的深度检测模型，使用 MediaPipe 预训练 HandLandmarker 做感知；不做手机端、网页端、VR 或多人协同；不以“替代游戏鼠标”为目标；所有识别均在本地完成，不上传摄像头画面。外部软件的原生笔压属于实验性增强，不作为主流程必需。

# 2 相关工作与竞品调研

## 2.1 代表性开源项目

调研时间为 2026 年 12 月至 2027 年 1 月，主要关注公开项目的功能定位与工程取舍，不复制其代码。

| 项目 | 主要能力 | 可借鉴之处 | 现有不足 |
|---|---|---|---|
| Gesture-Controlled-Virtual-Mouse | 移动、点击、双击、滚动、拖拽、音量亮度、语音指令 | 功能清单完整，演示性强 | 运行环境较老；参数固定；没有绘画语义与校准 |
| NonMouse | 摄像头俯拍、手放桌面、左右键、双击、滚动、全局热键 | 降低“一直举手”的疲劳，热键设计简洁 | 以鼠标为单一定位；缺少画板与可视化反馈 |
| ai-virtual-mouse / virtual-mouse | 基础光标与点击 | 最小闭包清晰 | 功能较简单，误触保护不足 |
| ai-virtual-mouse-controller | 状态机、拖拽、滚动、PPT 控制 | 已有“状态机”意识 | 仍以鼠标为单一定位 |

## 2.2 差异化定位

AirInk 的差异化集中在六点：

1. **双模式**：一套手势引擎同时服务桌面鼠标控制与绘画输入，区分“点击/拖拽”与“落笔/抬笔/笔压”的状态语义；
2. **防误触优先**：滞回阈值 + 停留确认 + 位移阈值 + 冷却 + 张开手掌安全暂停 + 丢失保护 + 急停热键，形成闭环；
3. **可校准、可调参、可 Profile**：五点透视校准、One Euro 平滑、前景应用自动切换、YAML 配置持久化；
4. **笔压与外部软件**：自有画板连续笔压；外部软件采用“鼠标笔 + 快捷键”的兼容路线；原生 PEN 注入列为 P2 实验；
5. **反馈式交互**：HUD 把系统识别状态显式反馈给用户，降低学习成本；首次使用向导负责教学与校准；
6. **量化评测**：同时提供合成关键点离线评测与真人评测脚本，指标覆盖事件正确性、校准误差、抖动、延迟、FPS、误触率与问卷。

# 3 系统设计

## 3.1 设计原则

- **可靠优先**：宁可漏检，不可误触；任何危险操作都可以被张开手掌或急停热键立即中止；
- **安全默认**：启动后默认暂停；设置/向导窗口在前台时暂停注入；手部丢失时自动抬起按键；
- **模块解耦**：采集、视觉、映射、状态机、输入执行与界面分离，核心算法不依赖 Qt/Win32，便于测试；
- **参数外置**：阈值、时长、平滑、Profile 与热键均写入 YAML；
- **低延迟、本地处理、隐私友好**：只处理最新帧；不保存、不上传摄像头画面；
- **工程可测**：状态机可用“合成/录制的关键点序列”回放做单元测试。

## 3.2 总体架构

![图 1 AirInk 系统架构](../images/00_architecture.png)

系统分为四层：

1. **输入层**：摄像头（OpenCV/DirectShow）或合成/JSONL 回放源，统一输出 `SourceFrame`；
2. **感知与决策层**：MediaPipe HandLandmarker（21 点，VIDEO 模式）→ 特征提取 → 五点校准/坐标映射/平滑 → 手势状态机；
3. **执行层**：`PointerEvent` 经 `InputExecutor` 分发到 Windows `SendInput`、自有画板或 HUD；
4. **横切关注点**：YAML 配置与 Profile、安全闭环、校准与 DPI、诊断日志。

线程模型如下：

- **UI 主线程**：PySide6 主窗口、HUD、画板、托盘与设置；
- **管线线程**：采集/推理、特征、状态机与输入执行（单循环，帧队列容量 1）；
- **热键线程**：`RegisterHotKey` + 线程消息循环，仅 Windows 使用；
- **Qt 信号槽**：工作线程通过信号向 UI 发送帧快照与事件日志，UI 不在工作线程中被直接操作。

## 3.3 关键数据流

```text
摄像头帧 / 合成关键点
      │  （只保留最新帧）
      ▼
HandLandmarker → (21,3) 归一化关键点
      ▼
特征提取：掌长归一化、指节夹角、捏合比、指尖距离
      ▼
五点校准/默认映射 → One Euro / EMA 平滑 → 屏幕物理像素
      ▼
手势状态机（mouse / draw）→ PointerEvent（MOVE / CLICK / DRAG / RIGHT / WHEEL / PEN / PAUSE）
      ▼
┌──────────────┬──────────────┬──────────────┐
▼              ▼              ▼
SendInput    自有画板       HUD/日志/诊断
```

校准模块负责把“摄像头归一化坐标”映射到“屏幕物理像素”；平滑模块在映射之后做抗抖；状态机输出的坐标与事件均使用物理像素，UI 绘制时再按 Qt 的逻辑坐标换算。

## 3.4 模块与代码结构

```text
airink/
├─ main.py
├─ pyproject.toml / requirements.txt
├─ configs/{default,demo_mouse,demo_draw,demo_calibration}.yaml
├─ models/hand_landmarker.task
├─ airink/
│  ├─ app.py               # 参数、Runtime/UI/HUD/托盘/热键装配
│  ├─ runtime.py           # 管线线程、UI 聚焦暂停、Profile、计数器
│  ├─ config.py            # dataclass 配置、校验、YAML、Profile 匹配
│  ├─ capture/sources.py   # 摄像头、合成演示、JSONL 回放
│  ├─ vision/
│  │  ├─ tracker.py        # MediaPipe HandLandmarker 封装
│  │  ├─ features.py       # 归一化特征/姿态判定
│  │  └─ gesture_fsm.py    # 防误触状态机
│  ├─ core/
│  │  ├─ calibration.py    # 归一化 DLT、绑定、五点采集
│  │  ├─ smoother.py       # One Euro / EMA
│  │  ├─ synthetic.py      # 合成关键点与剧情
│  │  ├─ rendering.py      # 预览绘制
│  │  └─ events.py         # PointerEvent 定义
│  ├─ actions/
│  │  ├─ backends.py       # SendInput 后端与记录后端
│  │  └─ executor.py       # 事件分发与按下状态维护
│  ├─ system/
│  │  ├─ screen.py         # 显示器/虚拟屏幕
│  │  ├─ foreground.py     # 前景进程与 DPI 感知
│  │  └─ hotkeys.py        # RegisterHotKey 线程
│  ├─ ui/
│  │  ├─ main_window.py    # 八页主界面
│  │  ├─ hud.py            # 透明穿透 HUD
│  │  ├─ canvas.py         # 自有画板
│  │  ├─ calibration_dialog.py
│  │  ├─ wizard.py         # 首次使用向导
│  │  ├─ tray.py
│  │  └─ ui_coords.py      # 物理像素 ↔ Qt 逻辑坐标
│  └─ eval/ + scripts      # 离线评测、截图、演示数据、模型下载
├─ tests/                  # pytest 测试夹具与 54 个用例
└─ docs/                   # 报告、图片、视频与提交文档
```

## 3.5 配置与持久化

配置使用 YAML，根结构包括 `camera`、`tracking`、`mapping`、`gestures`、`mode`、`auto_profile`、`hotkeys`、`security`、`ui`、`profiles`。默认配置位于 `configs/default.yaml`；用户修改保存到 `%APPDATA%\AirInk\config.yaml`（Windows）或 `~/.config/AirInk/config.yaml`（其他系统）。保存使用临时文件 + 原子替换，避免写入中断导致配置损坏。

# 4 关键技术实现

## 4.1 手部检测与特征提取

### 4.1.1 HandLandmarker 封装

`HandTracker` 使用 MediaPipe Tasks API 的 `HandLandmarker`，运行在 `VIDEO` 模式，本地加载 `models/hand_landmarker.task`。每帧输入 BGR 图像，转换为 RGB 后检测，输出 21 个归一化关键点与左右手标签。时间戳必须单调递增，封装中做了兜底。模型文件缺失时给出明确错误与下载脚本提示，不悄悄退化。

### 4.1.2 几何特征

所有距离用“腕关节 0 到中指根 9 的距离”（掌长）归一化，使特征不随手与摄像头的距离变化：

- 捏合比 `p = ||tip4 - tip8|| / palm_len`；
- 手指伸直判定：指节夹角 ≥ 阈值（默认 160°）**或** 指尖到腕距离 > 参考关节到腕距离 × 兜底比（默认 1.12）。角度与距离取“或”，既能在自然抖动下保持稳定，也能避免把弯曲手指误判为伸直；
- V 字：食指/中指伸直、无名指/小指收拢、食中指尖距离 ≥ 0.35；
- 双指并拢：食指/中指伸直、无名指/小指收拢、食中指尖距离 ≤ 0.25；
- 张开手掌：至少 4 指伸直；握拳：至多 1 指伸直；
- 点指：食指伸直，其余三指收拢。

姿态按“张开手掌 → V 字 → 双指 → 捏合 → 点指 → 握拳 → 未识别”的优先级分类。捏合还要求食指夹角不小于 120°，用于把“握拳时拇指与食指偶然靠近”排除掉。

表 4-1 给出了主要姿态的判定条件（参数均可在“手势与阈值”页调整）：

| 姿态 | 判定条件 | 用途 |
|---|---|---|
| 点指 | 食指伸直，中指/无名指/小指收拢 | 鼠标光标、笔尖悬停 |
+| 捏合 | 拇指-食指归一化距离 < pinch_enter，且食指夹角 ≥ pinch_min_index_angle | 单击、拖拽、落笔/笔压 |
+| V 字 | 食指/中指伸直，无名指/小指收拢，食中指尖距离 ≥ 0.35 | 右键 / 调色菜单 |
+| 双指并拢 | 食指/中指伸直，无名指/小指收拢，食中指尖距离 ≤ 0.25 | 滚轮滚动 |
+| 张开手掌 | 至少 4 指伸直 | 立即暂停并抬键 |
+| 握拳 | 至多 1 指伸直 | P1 相对模式离合（规划） |

### 4.1.3 合成关键点与回放

为了在没有摄像头时验证状态机，项目内置 `Storyboard`：用参数化的 21 点局部手模型生成点指、捏合、V 字、双指、张开手掌与握拳，并按时间轴插值出剧情（悬停、单击、双击、拖拽、右键确认、滚动、绘制爱心/波浪）。另有 JSONL 回放源，可加载录制或导出的关键点序列。合成输入在 UI 与开始界面上明确标注“合成演示”，不会被当作真实检测结果。

## 4.2 手势状态机

### 4.2.1 状态与事件

鼠标模式下，状态机内部状态包括 `HOVER`、`PINCH_ARMED`、`DRAG`、`SCROLL_ARMED`、`SCROLL`、`V_ARMED`、`V_FIRED`、`PAUSED`、`SUSPENDED`、`LOST` 等。状态机每次更新返回事件列表与状态快照，事件类型覆盖移动、左键按下/抬起、单击、右键、滚轮、落笔/抬笔/笔压、暂停/恢复。状态机不读取摄像头，也不调用系统 API，因此可以离线回放测试。

### 4.2.2 防误触规则

- **滞回**：捏合进入阈值 0.30、退出阈值 0.45，避免在临界点反复触发；
- **连续帧确认**：姿态需连续确认 2 帧才生效，降低单帧抖动误判；
- **单击 vs 拖拽**：捏合确认后，释放快（≤220ms）且位移小（≤6px）才触发单击；保持 ≥220ms 或位移 >6px 进入拖拽，进入时补发左下、释放时补发左上；
- **双击**：两次单击间隔 ≤350ms 且位置相近（≤40px）时，第二次事件的 `meta.double` 置真，由 Windows 按系统双击时间识别；
- **右键**：V 字连续保持 ≥0.35s，HUD 显示进度环，走满触发一次；中途变为其他姿态即取消；
- **滚动**：双指姿态稳定 ≥150ms 后才锁定光标并开始累计滚轮；滚动手势期间不移动光标；离开姿态恢复；
- **冷却**：每个动作后有 150ms 冷却，防止一次捏合触发多次事件；
- **动作期间互斥**：捏合/拖拽期间不再识别 V 字与滚动；V 字期间也不启动捏合。

### 4.2.3 绘画模式

绘画模式复用了捏合判定，但状态语义不同：

- 捏合确认后进入 `PEN_PENDING`（笔尖稳定中），等待约 80ms 的落笔锚点窗口；期间只移动光标、不绘制，以减轻落笔瞬间的“钩状拖痕”；
- 到达窗口后发出 `PEN_DOWN` 与 `PRESSURE`，之后每帧携带压力；
- 松开捏合发出 `PEN_UP`；如果捏合时间太短，则在松开时补一个“点”；
- 笔压由捏合比映射：`p=0.05→最大压力，p=0.45→最小压力`，默认映射到 [0.15, 1.0]；
- 绘画模式下 V 字同样可以触发右键/调色菜单，但只在未落笔时生效。

### 4.2.4 暂停、丢失与急停

- **启动默认暂停**：状态机初始为 `PAUSED`，用户点击“启用输入”或按热键后才进入 HOVER；
- **张开手掌暂停**：任何模式下识别到张开手掌并保持约 150ms，立即抬起所有按键并进入暂停；必须手动恢复；
- **手部丢失**：短时丢失（<250ms）保持按键与状态；超过 250ms 自动补发左键/落笔的 up 事件、冻结光标并进入 `LOST`，恢复后从 HOVER 重新开始，不补发历史事件；
- **急停**：全局热键（默认 `Ctrl+Alt+Q`）触发暂停，并补齐所有 up 事件；恢复必须由用户手动操作；
- **本窗口聚焦暂停**：当检测到前台进程就是 AirInk 自身时，状态机进入 `SUSPENDED`，不向系统注入事件；自有画板页面是例外，事件直接送入画板。

## 4.3 五点透视校准

### 4.3.1 单应矩阵

用户在屏幕四角与中心各采集一个样本：把蓝色指尖点移到高亮目标圆环内并稳定约 0.5 秒，采集器记录“原始归一化坐标 → 目标屏幕物理像素”的样本对。四角点使用归一化直接线性变换（DLT）估计单应矩阵，中心点只用于校验误差：

```text
[u]   [h00 h01 h02] [x]
[v] ∝ [h10 h11 h12] [y]
[1]   [h20 h21 h22] [1]
```

实现中先对点集做 Hartley 归一化，再做 SVD 求齐次解；相比直接用 OpenCV，独立实现便于单元测试与理解。

### 4.3.2 舒适区与默认映射

未校准或选择默认映射时，只使用摄像头画面中央 `comfort` 比例的区域映射整个目标屏幕：

```text
u = 0.5 + (x - 0.5) / comfort
v = 0.5 + (y - 0.5) / comfort
像素 = (left + u*(width-1), top + v*(height-1))
```

`comfort` 默认 0.80。它减少了“手要伸到画面边缘”的疲劳；校准后则可获得更高的边角精度。

### 4.3.3 DPI 与多显示器

程序启动时调用 `SetProcessDpiAwarenessContext(-4)` 声明 Per-Monitor V2 DPI 感知，映射与注入一律使用物理像素。Qt 控件的 geometry/paint 使用逻辑像素，因此 UI 层通过 `ui_coords.py` 按显示器把物理坐标线性映射到对应 QScreen 的逻辑坐标；HUD、校准目标、画板取点都经过该换算。这样在 200% 缩放（本机实测 3120×2080 物理 / 1560×1040 逻辑）下不会出现“光标和视野差一倍”的问题。多显示器场景支持选择主屏、全部显示器或指定显示器；切换目标屏幕会清空旧校准并要求重新校准。

## 4.4 平滑与防抖

默认使用 One Euro Filter（Casiez 等，2012）：以速度为输入自适应地改变截止频率，静止时低截止频率抑制抖动，快速移动时提高截止频率降低延迟。参数 `min_cutoff`、`beta`、`d_cutoff` 外置可调；备选 EMA（α=0.35）与关闭。平滑器在每次手部丢失时重置，避免手重新出现时从旧位置缓慢滑出。

```python
dt = max(t - prev_t, 1e-3)
derivative = (value - prev_value) / dt
edx = lowpass(derivative, alpha(d_cutoff, dt))
cutoff = [min_cutoff + beta * abs(v) for v in edx]
smoothed = lowpass(value, alpha(cutoff, dt))
```

## 4.5 Windows 输入注入与热键

### 4.5.1 SendInput

`WindowsInputBackend` 通过 ctypes 构造 `INPUT/MOUSEINPUT` 结构，使用：

- `MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK` 移动光标；
- `LEFTDOWN/LEFTUP`、`RIGHTDOWN/RIGHTUP`、`WHEEL` 发送动作；
- 坐标按虚拟屏幕物理尺寸归一化到 0~65535，避免多屏时只覆盖主屏。

单击与右键将“移动 + down + up”打包为一次 `SendInput` 调用；拖拽与落笔维护按下状态，急停/退出时由 `release_all()` 补齐 up 事件，避免按键卡住。若 `SendInput` 返回数量不足，会记录错误并在诊断中提示（常见原因是目标窗口以管理员权限运行触发了 UIPI）。

### 4.5.2 全局热键

热键通过 `RegisterHotKey(NULL, id, mods, vk)` 注册到独立线程的消息队列，线程内 `GetMessageW` 接收 `WM_HOTKEY` 并通过 Qt 信号排队到主线程。默认绑定：`Ctrl+Alt+P` 暂停/恢复、`Ctrl+Alt+1/2` 切换模式、`Ctrl+Alt+Q` 急停、`Ctrl+Alt+Z` 画板撤销。注册冲突会通过失败信号反馈到诊断页与事件日志。

## 4.6 悬浮 HUD

HUD 是一个覆盖整个虚拟桌面的无边框透明窗口，使用 `FramelessWindowHint | Tool | WindowStaysOnTopHint | WindowTransparentForInput | WindowDoesNotAcceptFocus`，Windows 下额外设置 `WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW` 扩展样式，保证不抢焦点、不拦截鼠标、不出现在任务栏。它以 33ms 周期重绘：

- 光标环：鼠标模式蓝色、绘画模式橙色；暂停灰红、丢失灰色；
- 确认进度弧：右键 V 字、张开手掌暂停、捏合拖拽准备；
- 笔压弧：绘画模式下用橙色弧显示 0~100% 压力；
- 光标旁状态标签与右下角模式徽标（当前手势、FPS、输入源、急停提示）；
- 暂停/急停时的顶部提示条与全屏边缘红框。

![图 2 HUD 鼠标模式示意（合成演示，叠加桌面背景）](../images/11_hud_mouse_desktop.png)

![图 3 HUD 绘画模式示意](../images/12_hud_draw_desktop.png)

![图 4 HUD 暂停提示示意](../images/13_hud_paused_desktop.png)

## 4.7 自有画板

画板使用 `QImage` + `QPainter` 实现，支持鼠标绘制与隔空绘制两种输入。隔空绘制时，程序把屏幕物理坐标换算为画板局部坐标；只有指尖落在画板矩形内才开始/继续笔迹，离开则断开，避免把线条画到画板外。笔宽根据压力做 `0.22 + 0.78 * pressure` 缩放；橡皮通过白色覆盖实现；撤销/重做缓存最近 40 步；导出为 PNG；支持清空与重做栈清空。

![图 5 自有画板界面（合成演示截图）](../images/06_canvas.png)

## 4.8 Profile、模式与优先级

Profile 按前景进程名匹配（大小写不敏感），可选用窗口标题关键字进一步限定；匹配顺序按 YAML 中的 Profile 顺序。默认示例：`mspaint.exe`/`krita.exe` → 绘画模式，`explorer.exe`/浏览器/PPT → 鼠标模式。自动切换只在“本应用不在前台”且目标模式与当前模式不同时发生，避免用户正在调设置时模式被切走。模式切换会先释放当前所有按键与笔迹，再清空瞬态，防止跨模式的状态污染。

## 4.9 合成回放与可测试性

`SyntheticSource` 以 30fps 的节奏从 `Storyboard` 取帧，`ReplaySource` 以 JSONL 中记录的时间戳回放。二者与摄像头共用一个 `Runtime` 管线，因此可以在没有摄像头、没有 MediaPipe 的环境下验证：

- 特征提取与姿态分类；
- 状态机事件序列（点击、双击、拖拽、右键、滚动、落笔、抬笔、暂停、丢失）；
- 校准采集与中心点误差；
- HUD/画板/主窗口的 UI 逻辑。

离线合成评测结果见第 6.3 节；所有测试数据与脚本可复现。

# 5 交互设计与用户体验

## 5.1 首次使用向导

首次启动时，主窗口弹出向导：欢迎 → 确认输入源 → 五点校准 → 认识手势 → 完成。向导把“能否用”拆成最小可检查步骤，并允许“稍后再说”。输入源页面显示当前源与运行状态，校准页可以直接打开校准对话框，并说明默认映射的优缺点。

## 5.2 主界面

主界面采用左侧导航 + 右侧内容区：

- **概览**：四个状态卡（模式、跟踪、手势、性能）、实时预览、启用/暂停、重新校准、最近事件；
- **校准**：当前校准状态、误差、目标屏幕尺寸、五点示意图与步骤；
- **手势与阈值**：可调参数表单与手势速查卡；
- **模式与 Profile**：鼠标/绘画单选、自动切换开关、Profile 表格；
- **摄像头与输入**：输入源、摄像头、合成/回放、平滑、HUD、安全与热键；
- **画板**：工具栏、画布、笔压条；
- **诊断**：FPS、推理耗时、延迟、事件计数与日志；
- **关于**：功能、隐私、技术栈与致谢。

![图 6 主界面概览页（合成演示截图）](../images/01_overview.png)

## 5.3 校准体验

校准对话框铺满目标屏幕，显示五个目标点；当前目标高亮并显示保持进度环，系统实时算出的指尖位置以蓝色圆点显示。用户不需要记住“绝对坐标”，只需把蓝点移入圆环。完成五个点后显示中心点误差与角点误差；误差偏大时建议重新校准。按 Esc 或点击取消会恢复旧校准，避免误操作导致校准数据丢失。

![图 7 五点校准对话框](../images/09_calibration_dialog.png)

![图 8 校准结果与中心点误差](../images/10_calibration_result.png)

## 5.4 安全与反馈细节

- 启动默认暂停；HUD 顶部显示“尚未启用”，不绘制会挡住桌面的光标环；
- 任何暂停都会立即抬起鼠标左键与画笔，HUD 用红色边框与顶部提示说明原因；
- 本应用窗口在前台时 HUD 提示“窗口聚焦 · 注入暂停”，用户离开窗口后自动恢复（前提是用户已点击启用）；
- 画板页面是一个例外：它不向系统注入，而是把事件直接送进画板；
- 热键冲突、模型缺失、摄像头权限、UIPI 限制等错误都会在界面或诊断页给出原因与处理建议。

## 5.5 错误处理与降级

- 摄像头不存在或权限被占用：提示设备编号与检查建议，并在设置中支持切换输入源；
- 模型缺失：提示运行 `scripts/download_model.py`；
- 热键注册失败：诊断页显示失败组合与原因，其他热键仍可用；
- 输入后端不可用（非 Windows 或初始化失败）：降级为空后端，界面仍可运行用于展示/调试；
- 合成缺少摄像头：提供合成演示与 JSONL 回放，不假装有真实手部数据，并在界面标注。

# 6 测试与评测

## 6.1 测试环境

- 开发与自动化测试环境：WSL2 Linux，Python 3.12.16，MediaPipe 1.5.0，OpenCV 5.1.0，PySide6 6.12.1，NumPy 2.6.0；
- Windows 环境：Windows 11 64 位，Python 3.11.9，MediaPipe 1.5.0，PySide6 6.12.1，显示器 3120×2080 物理像素（200% 缩放，逻辑 1560×1040）；
- 测试硬件：无独立 GPU 要求，MediaPipe 使用 CPU/XNNPACK。

## 6.2 自动化测试

`pytest` 共 54 个用例，全部通过。用例分布：

| 测试文件 | 用例数 | 覆盖内容 |
|---|---:|---|
| test_features.py | 11 | 6 种姿态分类、含噪鲁棒性、压力单调性、关节角、非法输入 |
| test_smoother.py | 5 | 关闭/EMA/One Euro 首样本与重置、抖动抑制、阶跃响应 |
| test_calibration.py | 7 | 默认映射往返、单应矩阵恢复、中心误差、采集保持/重置、映射与钳制 |
| test_fsm.py | 18 | 移动、单击、双击、冷却、拖拽、V 字右键、滚动、暂停、丢失、模式切换、落笔/笔压/点、挂起与恢复 |
| test_config.py | 6 | 默认配置、存取往返、非法阈值、Profile 匹配、恢复默认、热键解析 |
| test_executor.py | 3 | 事件分发、成对释放、后端创建 |
| test_runtime_pipeline.py | 2 | 合成帧驱动真实 Runtime 管线；默认暂停 |
| test_ui_smoke.py | 2 | 主窗口构建与八个页面切换；主题资源存在 |

在 Windows 上也执行过同一套测试（离屏 Qt），结果一致。这里需要说明：自动化测试验证的是状态机与代码路径，不等价于真人手部在真实摄像头下的绝对成功率。

## 6.3 离线合成评测

评测脚本：`python scripts/eval_offline.py`；结果文件：`docs/evaluation/offline_metrics.json`。以下结果均基于合成关键点，不代表真人测评。

### 6.3.1 姿态分类噪声鲁棒性

为每个姿态生成 100 个样本，在归一化关键点上叠加高斯噪声 σ（1.0 等于画面宽度）：

| 噪声 σ | 分类准确率 | 样本数 |
|---:|---:|---:|
| 0.000 | 100.0% | 600 |
| 0.001 | 100.0% | 600 |
| 0.002 | 100.0% | 600 |
| 0.003 | 99.3% | 600 |
| 0.004 | 99.2% | 600 |
| 0.006 | 97.8% | 600 |

σ=0.002 约相当于 640px 输入画面中的 1.3px 抖动。误差主要集中在双指并拢姿态（指尖距离接近阈值）。这一步主要验证：特征阈值和兜底判定在合理抖动下不会立刻崩坏。

### 6.3.2 事件序列正确性

以 30fps 回放剧情并统计除 MOVE 外的关键事件：

| 场景 | 模式 | 时长 | 关键事件 | 单帧算法耗时中位数 |
|---|---|---|---:|---:|
| mouse_demo | mouse | 9.2s | click×2（含一次双击标记）、left_down×1、left_up×1、right_click×1、wheel×61 | 0.040 ms |
| draw_demo | draw | 11.0s | pen_down×2、pressure×196、pen_up×2、right_click×1 | 0.041 ms |

这说明在理想合成输入下，状态机能够按预期产生单击/双击、拖拽、右键、双向滚动与两段完整笔迹；没有出现“拖拽后误成单击”或“V 字重复触发”。

### 6.3.3 校准误差

| 噪声 σ | 角点平均误差 | 中心点校验误差 |
|---:|---:|---:|
| 0.000 | 0.00 px | 0.00 px |
| 0.001 | 0.00 px | 3.44 px |
| 0.002 | 0.00 px | 6.87 px |
| 0.003 | 0.00 px | 10.29 px |
| 0.005 | 0.00 px | 17.13 px |

角点用 4 点拟合，4 点单应矩阵在数学上可以完美通过 4 个点，因此角点平均误差为 0 是正常现象；**中心点误差才是本实验关心泛化误差**。在 1920×1080 目标屏上，σ=0.002 时中心误差约 7px（约 0.35% 屏宽）。

## 6.4 性能与资源

- 特征提取 + 映射 + 平滑 + 状态机的算法耗时中位数约 0.04 ms/帧（Python，测试环境），相对 MediaPipe 推理可以忽略；
- HandLandmarker 在 640×480 空白/噪声帧上的 CPU 推理实测约 10–20 ms/帧（测试环境，含模型已热加载）；
- 目标指标：推理帧率 ≥25 FPS、端到端延迟 <120ms、CPU < 单核 35%、内存 <500MB、连续运行 30 分钟无崩溃。本次提交未采集这些真机性能数据；目标值仅作为后续在真实场景验证时的参考。

## 6.5 真实场景测试边界

本项目在开题时计划了 T01–T20 人工测试用例和 A–I 量化评测（见附录 C）。**团队决定本次提交不做真实场景测试**，即不使用真实摄像头、真人手部、外部绘画软件或真实 Windows 桌面对抗性场景来验收；以下内容**不冒充已完成**：

- 真人手部在真实摄像头下的点击成功率、误触率、拖拽成功率；
- 在 MS Paint/Krita 中由真人手部触发的落笔、右键、滚轮与撤销；
- 125%/150% 缩放下真机目视验收、双显示器与弱光测试；
- 30 分钟连续运行与用户问卷。

这些场景测试的执行脚本、操作步骤与记录表保留在 `docs/评测记录表.md` 与附录 C 中，作为后续工作参考，**不属于本次提交的必需项，也不需要在提交前完成**。

交付的演示视频（3 分 55 秒）基于合成关键点回放，并在画面与旁白中标注；它展示的是应用真实界面、HUD 组件与状态机输出，不是真实摄像头录屏。

## 6.6 局限与效度说明

- 合成关键点的噪声模型不能替代真实 MediaPipe 检测误差、遮挡、手型差异和光照影响；
- 状态机事件正确不等价于 Windows 实际注入成功；UIPI、目标软件焦点、双击时间设置都会影响最终体验；
- 在没有真实摄像头和目标软件测试的情况下，不应对外宣称“已达到 90% 点击成功率”等指标；
- 报告中的 0.04 ms/帧是算法层耗时，不是端到端体验延迟。

# 7 部署与使用

## 7.1 环境要求

- Windows 10 21H2 及以上 / Windows 11 64 位；
- Python 3.10–3.12（推荐 3.11）；8GB 内存；720p 及以上摄像头；无需独立 GPU；
- 普通权限运行即可；不要操作以管理员权限运行的窗口（Windows UIPI 限制）。

## 7.2 安装

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
python -m pip install -U pip
pip install -r requirements.txt
python scripts\download_model.py
python main.py
```

模型文件位于 `models/hand_landmarker.task`，脚本会打印 SHA-256 与官方来源。`models/README.md` 与 `THIRD_PARTY_NOTICES.md` 记录来源与许可。

## 7.3 运行方式

```powershell
python main.py                                    # 正常启动（默认摄像头）
python main.py --config configs\demo_mouse.yaml   # 合成鼠标演示
python main.py --config configs\demo_draw.yaml    # 合成绘画演示
python main.py --config configs\demo_calibration.yaml
python main.py --source synthetic --scenario mouse_demo --no-wizard
python main.py --demo --simulate-input            # 演示模式 + 不注入真实输入
```

首次启动弹出向导；之后每次启动默认暂停，点击“启用输入”或按 `Ctrl+Alt+P` 恢复。`--demo` 模式会关闭“本窗口聚焦暂停”、启动即运行，仅用于演示/测试，不应作为日常安全配置。

## 7.4 操作速查

| 动作 | 鼠标模式 | 绘画模式 |
|---|---|---|
| 移动 | 食指指尖 | 食指指尖（笔尖） |
| 左键/落笔 | 拇指-食指快速捏合后松开 | 拇指-食指捏合后松开/等待锚点后落笔 |
| 拖拽 | 捏合保持 ≥220ms 或移动 >6px | — |
| 右键 | V 字保持 0.35s | V 字保持 0.35s（未落笔时） |
| 滚动 | 双指并拢上下移动 | — |
| 暂停 | 张开手掌 ≥150ms | 张开手掌 ≥150ms（先抬笔） |
| 急停 | Ctrl+Alt+Q | Ctrl+Alt+Q |
| 模式切换 | Ctrl+Alt+1 / Ctrl+Alt+2 | 同左 |
| 画板撤销 | Ctrl+Alt+Z（或画板按钮） | 同左 |

## 7.5 故障排查

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 找不到模型 | 未下载 `.task` 文件 | 运行 `scripts/download_model.py` |
| 打不开摄像头 | 被占用、权限未开、编号错误 | 关闭占用程序；Windows 相机隐私设置；换编号 |
| 热键无效 | 被其他软件占用 / 非 Windows | 诊断页查看注册失败信息，换组合键 |
| 点击无反应 | 目标窗口管理员权限（UIPI） | 以相同权限运行，或不要操作管理员窗口 |
| 坐标偏移 | 缩放/多显示器 | 重新校准；确认目标屏幕设置 |
| 暂停后无法恢复 | 急停/张手暂停 | 按 `Ctrl+Alt+P` 或托盘恢复输入，确认已点击启用 |

## 7.6 打包

使用 `PyInstaller 6.22.3 --onedir`，连同 `models/`、`configs/`、`assets/` 一起分发；构建脚本见 `scripts/build_windows.ps1`。已在本机 Windows（Python 3.11.9）构建出 `dist/AirInk/AirInk.exe`（约 439 MB），并以离屏方式启动做了冒烟测试：应用、主窗口、合成输入管线与启动流程正常，无错误日志。本次提交未在干净 Windows 机器上完成完整 GUI/摄像头/热键验收，该验收留作后续工作。由于打包依赖当前机器的 PySide6/MediaPipe/OpenCV 版本，后续在干净机器上验证时需确认依赖兼容；大型依赖也使安装包体积明显大于源码。

# 8 创新点、局限与改进

## 8.1 创新点

1. 一套手势引擎同时服务于鼠标与绘画，且状态机层明确区分“点击/拖拽”与“笔压/笔迹”语义；
2. 把安全机制当作一等功能：启动暂停、张手暂停、丢失抬键、急停、本窗口聚焦暂停、按键成对释放；
3. 可校准、可 Profile、可外置调参的工程化交互层；
4. 用 HUD 将识别状态、确认进度与笔压显式反馈；
5. 提供可复现的合成回放与离线评测，让状态机在无摄像头环境下也能回归测试；
6. 完整的中文界面、首次向导、诊断页与错误提示。

## 8.2 局限

- 尚未在真实 Windows 摄像头与真人手部上完成量化 A/B 评测；报告只给出离线合成指标；
- P1 中的相对模式、自定义映射、外部软件笔刷快捷键、横向滚动与热重载未实现；P2 中只保留了设计与可扩展点；
- 原生 PEN 注入未实现；外部软件仍走鼠标注入，无法传压力；相关设想列在项目方案的 P2，不作为主流程；
- 多显示器的 HUD 覆盖与不同 DPI 组合本次未在真实场景实测；
- 本次提交的界面截图与交付的演示视频均以合成关键点回放为主；真实手部场景未纳入本次提交，留作后续工作。

## 8.3 改进方向

- 后续可在真实场景中按附录 C 采集点击成功率、误触率、拖拽成功率、延迟、问卷等数据；
- 加入“停留点击（dwell）”与自定义手势学习；用录制数据训练轻量分类器；
- 引入相对模式与握拳离合，降低大屏疲劳；
- 为 Paint/Krita/Photoshop/SAI 建立可配置的笔刷快捷键模板；
- 用 Windows Synthetic Pointer API 探索原生笔压注入并给出兼容性矩阵；
- 增加姿势练习模式（当前已有速查卡与 HUD 实时反馈）。

# 9 团队分工与进度

## 9.1 角色分工

分工如下：

| 成员 | 主要职责 | 交付 |
|---|---|---|
| 王海兵（2513204，视觉与算法） | 采集/推理封装、特征与姿态、手势状态机、One Euro、回放测试夹具 | tests/test_features.py、test_fsm.py、test_smoother.py |
| 赵增豪（2512349，Windows 系统） | SendInput、RegisterHotKey、DPI/多屏、Profile、打包 | actions/、system/、scripts/build_windows.ps1 |
| 陈绘羽（2510543，界面与交互） | 主窗口八页、HUD、校准向导、画板、托盘、首次向导 | ui/ 全部界面代码 |
| 郭宇情（2512401，测试与交付） | 测试计划、指标脚本、文档、视频、提交材料 | docs/、tests/test_runtime_pipeline.py、评测脚本 |

文档、界面与测试由全员交叉 Review；任何成员不得直接复制外部代码，参考来源在 THIRD_PARTY_NOTICES.md 中列明。

实现与文档整理使用了 AI 编程助手作为辅助工具；需求定义、方案取舍、运行验证、测试与最终提交由项目组负责。

## 9.2 里程碑

| 时间 | 计划 | 完成情况 |
|---|---|---|
| 第 1 周 | 环境、最小闭环、SendInput/模型验证 | 完成；模型与输入后端可加载 |
| 第 2 周 | 鼠标模式闭环、校准、HUD、回放测试 | 完成；54 项自动化测试通过 |
| 第 3 周 | 绘画模式、画板、Paint/Krita | 画板与绘画状态机完成；Paint/Krita 真实场景验收不在本次提交范围 |
| 第 4 周 | 体验、诊断、打包、真机评测 | 体验/诊断完成；PyInstaller onedir 已生成并离屏启动通过；真实场景评测不在本次提交范围 |
| 第 5 周 | 报告、视频、提交 | 报告与提交文档完成；演示视频完成（3 分 55 秒，合成关键点回放） |

# 10 结论

AirInk 完成了一个从“MediaPipe 手部关键点”到“Windows 桌面可操作输入”的完整应用原型：它不只是一个能移动光标的手势 Demo，而是一个把校准、平滑、防误触、安全暂停、反馈 HUD、双模式绘画、配置/Profile、诊断与可测试性都纳入考虑的空中输入层。自动化测试与离线合成评测证明核心状态机与算法路径是可复现、可回归的；真实手部与目标软件上的效果未纳入本次提交的验证范围，这一边界已在报告中明确说明。

# 参考文献

[1] Zhang F, Bazarevsky V, Vakunov A, et al. MediaPipe Hands: On-device Real-time Hand Tracking. arXiv:2006.10214, 2020.

[2] Google MediaPipe. Hand Landmarker task guide and model card. https://developers.google.com/mediapipe/solutions/vision/hand_landmarker

[3] Casiez G, Roussel N, Vogel D. 1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in Interactive Systems. CHI 2012. DOI: 10.1145/2207676.2208639.

[4] Hartley R, Zisserman A. Multiple View Geometry in Computer Vision. 2nd ed. Cambridge University Press, 2004.

[5] Microsoft. SendInput function. https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput

[6] Microsoft. RegisterHotKey function. https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey

[7] Microsoft. InjectSyntheticPointerInput function. https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-injectsyntheticpointerinput

[8] Viral-Doshi. Gesture-Controlled-Virtual-Mouse. https://github.com/Viral-Doshi/Gesture-Controlled-Virtual-Mouse

[9] takeyamayuki. NonMouse. https://github.com/takeyamayuki/NonMouse

[10] ravigithub19. ai-virtual-mouse. https://github.com/ravigithub19/ai-virtual-mouse

[11] priscilla1207. virtual-mouse. https://github.com/priscilla1207/virtual-mouse

[12] ai-virtual-mouse-controller. PyPI. https://pypi.org/project/ai-virtual-mouse-controller/

# 附录 A 关键配置节选

```yaml
tracking:
  source: camera            # camera / synthetic / replay
  scenario: mouse_demo
gestures:
  pinch_enter: 0.30
  pinch_exit: 0.45
  click_max_ms: 220
  click_max_px: 6
  drag_hold_ms: 220
  double_click_ms: 350
  right_click_hold_ms: 350
  scroll_enter_ms: 150
  scroll_gain: 1200
  confirm_frames: 2
  cooldown_ms: 150
  lost_hand_ms: 250
  palm_pause_ms: 150
  anchor_wait_ms: 80
  anchor_max_px: 6
  pressure_min: 0.15
  pressure_max: 1.00
security:
  pause_on_own_window: true
  start_paused: true
```

# 附录 B 测试与复现命令

```powershell
# 自动化测试
pytest -q

# 离线合成评测（输出 docs/evaluation/）
python scripts\eval_offline.py

# 生成合成回放数据（data/mouse_demo.jsonl 等）
python scripts\make_demo_data.py

# 生成界面/校准/HUD 截图（离屏）
python scripts\screenshot_ui.py
python scripts\screenshot_dialogs.py
python scripts\render_hud.py
```

# 附录 C 真人验收与量化评测流程

以下 T01–T20 与 A–I 来自项目方案，作为后续真实场景验证的参考流程（本次提交未包含）：

- T01 首次向导与五点校准；T02 光标四角到达与抖动；T03 单击 10 次成功 ≥9；T04 双击打开；T05 拖拽文件；T06 右键；T07 滚动；T08 张手暂停；T09 热键急停/恢复；T10 丢失/遮挡；T11 Paint；T12 Krita；T13 画板笔压/撤销/导出；T14 125%/150% 缩放；T15 双显示器；T16 弱光；T17 30 分钟连续运行；T18 设置重启恢复；T19 非管理员运行；T20 本应用窗口聚焦暂停。
- A 点击成功率（3 轮×20 次）；B 误触率（5 分钟非点击任务）；C 拖拽成功率（10 次）；D 画板折线/圆平均偏差与断点率；E 鼠标位置标准差（手静止 5s）；F 端到端延迟；G FPS/CPU/内存/丢帧；H 5–10 名同学 1–5 分问卷；I 至少一组 A/B 对比（平滑或阈值）。

后续若执行这些场景测试，可将原始记录与截图放入 `docs/evaluation/`，并按“环境—方法—结果—局限”补入报告。

# 附录 D 功能优先级对照

| 优先级 | 内容 | 状态 |
|---|---|---|
| P0-01 ~ P0-16 | 向导、鼠标 6 动作、绘画、画板、丢失、HUD、配置、Profile、日志 | 已实现（真实场景目视验收不在本次提交范围） |
| P0-17 | PyInstaller 打包 | 已生成 onedir 包并离屏启动冒烟通过；干净机器与完整 GUI 验收不在本次提交范围 |
| P1-01 ~ P1-03 | 横向滚动、笔刷快捷键、多显示器/DPI 检测 | 部分（多显示器映射与 DPI 换算已实现；其余未做） |
| P1-04 ~ P1-10 | 相对模式、自定义映射、练习模式、画中画、统计面板、热重载 | 统计面板/速查卡部分实现；其余规划中 |
| P2 | 原生笔压、自定义手势学习、双手、语音、停留点击、双语/自启 | 未实现，保留设计入口 |
