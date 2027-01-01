# 演示视频说明

- 文件：`AirInk_隔空绘控组_演示视频.mp4`
- 时长：3 分 55 秒（234.9s，≤5 分钟）
- 规格：1920×1080，30fps，H.264 + AAC，中文旁白
- 旁白：`scripts/make_narration.py` 生成（edge-tts，zh-CN-XiaoxiaoNeural）

## 内容时间线

| 时间 | 内容 |
|---|---|
| 0:00–0:17 | 标题与项目定位 |
| 0:17–0:47 | 现有手势鼠标的六个工程问题 |
| 0:47–1:22 | 鼠标模式：真实应用界面（识别端）+ HUD 模拟桌面演示 |
| 1:22–1:49 | 输入注入与安全闭环 |
| 1:49–2:16 | 五点校准对话框与坐标/DPI 说明 |
| 2:16–2:40 | 绘画模式：自有画板慢放绘制演示 |
| 2:40–3:08 | 配置、Profile 与 HUD 说明 |
| 3:08–3:40 | 架构、工程验证与离线评测 |
| 3:40–3:55 | 总结与下一步 |

## 诚实标注

视频中的手部关键点使用项目内置的**合成关键点回放**驱动，不是真实摄像头拍摄；应用界面、HUD 组件、状态机事件与画板绘制由实际程序离屏渲染。HUD 覆盖在模拟桌面背景上，文件管理器交互为演示效果。

视频未包含真人手部与真实 Paint/Krita 外部软件片段。团队决定本次提交不做真实场景测试，因此真实手部与外部软件场景不作为本次提交内容；相关测试流程保留在实验报告附录 C 与 `docs/评测记录表.md`，作为后续工作参考。

## 复现生成过程

```powershell
python scripts\make_video_slides.py
python scripts\make_problem_clip.py
python scripts\capture_video_scenes.py overview --seconds 9.6 --fps 12
python scripts\capture_video_scenes.py canvas --seconds 10.6 --fps 12
python scripts\capture_video_scenes.py calibration --seconds 12 --fps 12
python scripts\capture_video_mock.py --seconds 27 --fps 15
python scripts\make_narration.py
python scripts\build_video.py
```

生成的帧与中间片段位于 `docs/video/frames/` 与 `docs/video/build/`，体积较大，提交源码包时可排除。
