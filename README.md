# AirInk 隔空绘控

> 基于 MediaPipe 的 Windows 隔空鼠标与绘画交互系统  
> **放下鼠标，隔空也能点、拖、写、画。**  
> GitHub：<https://github.com/Helios1919/AirInk>

![主界面](docs/images/01_overview.png)

AirInk 不是一个“能移动光标的手势 Demo”，而是给 Windows 增加一层**可校准、防误触、可暂停、能写能画**的空中输入层。

- **鼠标模式（Air Mouse）**：食指移动光标，拇指-食指捏合单击/双击/拖拽，V 字保持右键，双指并拢滚动；
- **绘画模式（Air Pen）**：食指为笔尖，捏合落笔、松开抬笔，捏合开度映射笔压；支持自有画板与外部绘画软件；
- **安全闭环**：启动默认暂停、张开手掌暂停、手部丢失抬键、全局急停、本应用窗口前台暂停注入、所有按键成对释放；
- **可校准/可调参**：五点透视校准（中心点校验）、One Euro 平滑、全部阈值可在界面/ YAML 中调整；
- **按应用 Profile**：Explorer/浏览器/PPT → 鼠标模式，Paint/Krita → 绘画模式；
- **反馈式交互**：透明穿透 HUD 显示光标环、确认进度环、笔压弧、模式与手势；
- **可测试**：54 个 pytest 用例 + 合成关键点回放 + JSONL 回放，没有摄像头也能回归状态机。

## 截图

| 概览 | 校准 | 画板 |
|---|---|---|
| ![](docs/images/01_overview.png) | ![](docs/images/02_calibration.png) | ![](docs/images/06_canvas.png) |

更多截图：`docs/images/`（首次向导、HUD、设置页、诊断等）。

## 快速开始（Windows）

环境：Windows 10 21H2+ / Windows 11 64 位，Python 3.10–3.12（推荐 3.11），720p 摄像头。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
python -m pip install -U pip
pip install -r requirements.txt
python scripts\download_model.py
python main.py
```

首次启动会弹出向导：欢迎 → 确认输入源 → 五点校准 → 手势教学 → 完成。每次启动默认暂停，点击“启用输入”或按 `Ctrl+Alt+P` 后开始。

### 没有摄像头也能体验

```powershell
python main.py --config configs\demo_mouse.yaml        # 合成演示：鼠标模式
python main.py --config configs\demo_draw.yaml         # 合成演示：绘画模式
python main.py --config configs\demo_calibration.yaml  # 合成演示：自动校准
python main.py --demo --source synthetic --simulate-input  # 不注入真实系统输入的安全演示
```

合成演示在界面与预览中标注 `SYNTHETIC DEMO` / “合成演示”，不会伪装成真实检测结果。

## 操作速查

| 动作 | 鼠标模式 | 绘画模式 |
|---|---|---|
| 移动 | 食指点指 | 食指点指（笔尖悬停） |
| 左键 / 落笔 | 拇指-食指快速捏合后松开 | 捏合：等待落笔锚点后落笔，松开抬笔 |
| 拖拽 | 捏合保持 ≥220ms 或移动 >6px | — |
| 双击 | 350ms 内两次单击 | — |
| 右键 | V 字保持 0.35s | V 字保持 0.35s（未落笔时） |
| 滚动 | 双指并拢上下移动 | — |
| 暂停 | 张开手掌保持 ≥150ms | 张开手掌（先抬笔） |
| 急停 | `Ctrl+Alt+Q` | `Ctrl+Alt+Q` |
| 模式 | `Ctrl+Alt+1` / `Ctrl+Alt+2` | 同左 |
| 画板撤销 | `Ctrl+Alt+Z` 或按钮 | 同左 |

## 安全说明

- 启动默认暂停；HUD 顶部会显示“尚未启用”；
- 本应用窗口占据前台时，状态机进入 `SUSPENDED`，不向系统注入；自有画板是例外（事件直接送入画板）；
- 手部丢失超过 250ms 会自动抬头/抬笔并冻结光标，恢复后从 HOVER 开始；
- 急停/暂停后必须手动恢复；急停热键默认 `Ctrl+Alt+Q`；
- Windows UIPI 不允许普通进程向管理员权限窗口注入输入；请以普通权限运行并避免操作管理员窗口；
- `--demo` 会关闭“本窗口聚焦暂停”并启动即运行，仅用于演示/测试，请勿作为日常配置。

## 项目结构

```text
airink/
├─ main.py                       # 启动
├─ airink/
│  ├─ app.py / runtime.py        # 应用装配与管线线程
│  ├─ config.py                  # dataclass 配置、校验、YAML、Profile
│  ├─ capture/sources.py         # 摄像头 / 合成演示 / JSONL 回放
│  ├─ vision/                    # HandLandmarker、特征、手势状态机
│  ├─ core/                      # 校准、平滑、合成数据、事件、预览
│  ├─ actions/                   # SendInput 后端与执行器
│  ├─ system/                    # 屏幕、前景进程、DPI、热键
│  ├─ ui/                        # 主窗口、HUD、画板、校准、向导、托盘
│  └─ logging_setup.py
├─ configs/                      # 默认配置与三种演示配置
├─ models/hand_landmarker.task   # 本地模型（来源/许可见 notices）
├─ tests/                        # 54 个 pytest 用例
├─ scripts/                      # 模型下载、演示数据、评测、截图、构建
├─ docs/
│  ├─ report/                    # 实验报告（md + docx）
│  ├─ submission/                # 提交文档
│  ├─ video/                     # 演示视频与脚本
│  ├─ images/                    # 界面/HUD/架构图
│  ├─ evaluation/                # 离线评测结果与记录表
│  └─ 评测记录表.md
└─ THIRD_PARTY_NOTICES.md / LICENSE
```

## 配置

默认配置：`configs/default.yaml`；用户保存的配置：`%APPDATA%\AirInk\config.yaml`（Windows）。  
常用入口：设置页可以修改输入源、摄像头、平滑、HUD、安全选项、热键、手势阈值与 Profile。

配置示例节选：

```yaml
tracking:
  source: camera            # camera / synthetic / replay
gestures:
  pinch_enter: 0.30
  pinch_exit: 0.45
  click_max_ms: 220
  right_click_hold_ms: 350
  scroll_gain: 1200
security:
  pause_on_own_window: true
  start_paused: true
```

## 测试

```powershell
pytest -q
python scripts\eval_offline.py
```

当前结果（Linux/WSL 开发环境 + 离屏 Qt）：**54 passed**。离线合成评测结果见 `docs/evaluation/offline_metrics.md`：

- 合成姿态分类在 σ=0.002 噪声下 100%，σ=0.006 下 97.8%；
- `mouse_demo` 事件：click×2（含双击标记）、drag×1、right-click×1、双向滚动；
- `draw_demo`：2 段完整笔迹、196 个压力事件、1 次右键；
- 五指算法层（特征+映射+平滑+FSM）约 0.04 ms/帧。

> 合成评测只验证算法流程，不代表真人手部成功率。真实场景测试记录模板见 `docs/评测记录表.md`（本次提交未包含真实场景测试）。

## 打包

见 `scripts/build_windows.ps1`（PyInstaller `--onedir`，携带 `models/`、`configs/`、`assets/`）。本机 Windows 已用 PyInstaller 6.22.3 生成 `dist/AirInk/AirInk.exe`（约 439 MB），并以离屏方式启动冒烟通过；大型可运行包作为可选交付放在提交包中，源码包不包含它；干净机器上的完整 GUI/摄像头/热键验收未纳入本次提交，留作后续工作。

## 文档

- [实验报告（Markdown 源）](docs/report/experiment_report.md)
- [实验报告（DOCX）](docs/report/AirInk_隔空绘控组_实验报告.docx)
- [提交文档（DOCX）](docs/submission/AirInk_隔空绘控组_提交文档.docx)（已按官方 Submission document 模板五节结构重排）
- [提交文档模板原件](docs/submission/Submission document - Project name.pdf)（Github link 已填入提交文档）
- [演示视频](docs/video/AirInk_隔空绘控组_演示视频.mp4)
- [评测记录表](docs/评测记录表.md)
- [离线评测结果](docs/evaluation/offline_metrics.md)
- [第三方声明](THIRD_PARTY_NOTICES.md)

## 当前验证边界

本项目已完成：

- 核心算法、状态机、配置、输入后端抽象、界面、HUD、画板、校准、向导、托盘与热键线程的代码实现；
- 54 项自动化测试（Linux 离屏与 Windows 离屏均通过）；
- MediaPipe HandLandmarker 在模型加载与空白/噪声帧上的推理冒烟测试；
- 离线合成评测与界面/校准/HUD 截图；
- PyInstaller `--onedir` 可运行包生成与离屏启动冒烟；
- 实验报告、提交文档与 3 分 55 秒演示视频（合成关键点回放演示，非真实手部录屏）。

本次提交的验证边界（团队决定不做真实场景测试，以下项目未纳入本次提交）：

- 真人手部 + 真实摄像头下的点击成功率、误触率、拖拽成功率；
- 在 MS Paint / Krita 中的真实外部软件绘制验收；
- 100%/125%/150% 缩放、双显示器、弱光、30 分钟连续运行的人工验收；
- PyInstaller 可运行包在干净机器上的完整 GUI/摄像头/热键验收；
- 真人用户问卷与 A/B 对比。

这些不代表实现不存在，而是本次提交的量化数据覆盖离线合成与自动化部分；真实场景测试的参考流程保留在实验报告附录 C 与 `docs/评测记录表.md`，作为后续工作。

## 许可与致谢

源码采用 MIT License（见 `LICENSE`）。第三方组件、模型与调研项目列表见 `THIRD_PARTY_NOTICES.md`。  
本项目未复制任何开源项目代码；参考项目仅用于研究功能与交互思路。
