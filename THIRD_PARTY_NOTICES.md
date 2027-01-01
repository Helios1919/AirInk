# Third-party notices

AirInk 的代码与界面为课程项目自研。以下组件、模型与参考资料仅用于功能实现、依赖或调研；
对应的许可与版权归各自作者所有。

## 运行依赖

| 组件 | 用途 | 许可 / 说明 |
|---|---|---|
| MediaPipe (Google) | 手部 21 点检测，HandLandmarker Tasks API | Apache License 2.0（媒体管线）；见 https://github.com/google-ai-edge/mediapipe |
| hand_landmarker.task | HandLandmarker 官方模型 | 来自 Google MediaPipe 官方模型库；以官方模型卡与 MediaPipe 许可为准 |
| OpenCV (opencv-python) | 摄像头采集、画面处理、缩放 | Apache License 2.0 |
| NumPy | 数组与矩阵计算 | BSD 3-Clause |
| PySide6 / Qt for Python | 桌面界面、HUD、画板、Qt 线程 | LGPL v3 / 商业许可（Qt Company）。分发打包产物时请遵守 LGPL v3，包括提供许可文本、允许替换 Qt 库等；源码分发不包含 Qt 二进制 |
| PyYAML | 配置读写 | MIT |
| Pillow | 图标/截图辅助（非运行时必需） | HPND / MIT-CMU 风格 |
| psutil | 可选系统指标 | BSD 3-Clause |
| pytest | 测试 | MIT |

## 模型文件

- 文件：`models/hand_landmarker.task`
- 大小：7,819,105 bytes
- 来源：`https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task`
- 获取日期：2027-01-01
- SHA-256：`fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`
- 说明：模型本地离线加载；本项目不训练、不修改模型权重。若官方模型卡对再分发有额外要求，以官方为准。

## 算法与论文

- Casiez G., Roussel N., Vogel D. *1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in Interactive Systems*. CHI 2012. 本项目按论文思想自实现 One Euro Filter，未复制论文/第三方代码。
- Hartley R., Zisserman A. *Multiple View Geometry in Computer Vision*, 2nd ed., Cambridge University Press, 2004. 单应矩阵与归一化 DLT 为通用算法，本项目自实现。
- Zhang F., Bazarevsky V., Vakunov A., et al. *MediaPipe Hands: On-device Real-time Hand Tracking*. arXiv:2006.10214, 2020.

## 调研项目（仅参考功能/交互思路，未复制代码）

- Viral-Doshi / Gesture-Controlled-Virtual-Mouse — https://github.com/Viral-Doshi/Gesture-Controlled-Virtual-Mouse
- takeyamayuki / NonMouse — https://github.com/takeyamayuki/NonMouse
- ravigithub19 / ai-virtual-mouse — https://github.com/ravigithub19/ai-virtual-mouse
- priscilla1207 / virtual-mouse — https://github.com/priscilla1207/virtual-mouse
- ai-virtual-mouse-controller — https://pypi.org/project/ai-virtual-mouse-controller/

## 官方文档

- MediaPipe Hand Landmarker: https://developers.google.com/mediapipe/solutions/vision/hand_landmarker
- SendInput: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- RegisterHotKey: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey
- InjectSyntheticPointerInput: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-injectsyntheticpointerinput
- Windows UIPI / integrity levels: https://learn.microsoft.com/en-us/windows/win32/winmsg/window-features#user-interface-privilege-isolation

## 字体与图形

- 文档/截图中的中文使用 Noto Sans CJK（SIL Open Font License），字体文件不随项目分发。
- `assets/icon.png`、`assets/icon.ico`、`assets/chevron_*.png`、架构图与界面截图由项目脚本生成，使用本项目的配色与文字；未使用第三方图片素材。

## 版权与学术诚信

- 本项目未克隆、未改皮任何开源项目；所有状态机、校准、平滑、HUD、画板、UI 与测试代码均为自研。
- 参考过的公开项目/论文已在上文与实验报告参考文献中列出，便于核查。
- 若后续加入新的第三方素材或代码，请在此文件中补充来源、许可与作者。

## AI 辅助说明

- 本项目的实现与文档整理使用了 AI 编程助手作为辅助工具。
- 需求定义、方案取舍、运行验证、测试与最终提交由项目组负责；所有第三方依赖与参考来源已在上文列明。
