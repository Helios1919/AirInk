"""生成演示视频旁白（edge-tts，中文女声；逐句合成并拼接，失败自动重试）."""
from __future__ import annotations
import asyncio, re, subprocess, time
from pathlib import Path
import edge_tts
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "video" / "audio"
OUT.mkdir(parents=True, exist_ok=True)
VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+8%"
FF = imageio_ffmpeg.get_ffmpeg_exe()

SEGMENTS = [
    ("01_title",
     "AirInk 隔空绘控，一个基于 MediaPipe 的 Windows 隔空鼠标与绘画交互系统。它把摄像头变成一层可校准、可暂停、能写能画的输入设备。接下来，我们用几分钟时间看看它是如何工作的。"),
    ("02_problem",
     "现有的手势鼠标项目，大多能移动光标，也能捏合点击，但真正用起来会发现问题不少：捏合阈值单一，自然挥手也会误触；手一直举着容易疲劳；系统识别到了什么，用户看不到；鼠标的点击、拖拽和绘画的落笔、抬笔、笔压又混在一起；换一台显示器，坐标还会偏移。AirInk 的设计目标，就是把这些工程问题变成一等功能。"),
    ("03_mouse",
     "先看鼠标模式。食指指尖控制光标，拇指与食指快速捏合再松开，是左键单击；三百五十毫秒内连续两次捏合触发双击；捏合保持超过二百二十毫秒，或者移动超过六个像素，就进入拖拽；V 字保持零点三五秒，HUD 的进度环走满后触发右键；双指并拢上下移动产生滚轮滚动。画面中的手部和光标来自合成关键点回放，每一步识别结果都会实时显示在预览和事件日志中。"),
    ("04_safety",
     "在真实使用时，输入会通过 Windows 的 SendInput 注入到前台应用。状态机为每个动作设置了滞回阈值、连续帧确认、位移与时长判定、冷却时间和手部丢失保护；启动默认暂停，张开手掌可以立即暂停，全局急停默认是 Ctrl+Alt+Q。所有按下的事件都保证成对释放，避免按键卡住。"),
    ("05_calibration",
     "为了让摄像头坐标和屏幕像素对齐，AirInk 提供五点校准：屏幕四角加中心，每个点只需要把食指指尖移入圆环并保持约半秒。四个角点用来拟合透视变换，中心点用来校验误差。校准完成后，HUD 和光标就会准确落在屏幕的每个位置；系统还声明了 Per-Monitor V2 DPI 感知，避免缩放导致的偏移。"),
    ("06_canvas",
     "切换到绘画模式，拇指与食指捏合就是落笔，松开就是抬笔，捏合的开度映射为笔压。自有画板支持压感笔宽、颜色、橡皮、撤销与重做，并可以导出 PNG。落笔前会有一个很短的锚点等待，减少起笔时的钩状拖痕。画笔的每一笔都来自状态机输出的笔压事件。"),
    ("07_profiles",
     "所有阈值都放在 YAML 配置里，也可以在主界面中实时调整。按前景应用自动切换 Profile：画图时自动切到绘画模式，回到浏览器或资源管理器自动切回鼠标模式。HUD 是一个透明、鼠标穿透、不抢焦点的悬浮层，显示光标环、进度环、笔压弧和模式徽标；暂停或手部丢失时，它会明确提示原因。"),
    ("08_architecture",
     "系统采用分层架构：摄像头或回放源进入媒体管线，依次经过特征提取、校准与平滑、手势状态机，最后分发给系统输入、画板和 HUD。实现使用 Python、MediaPipe、OpenCV、PySide6 和 ctypes。工程上提供了五十四项自动化测试，以及可复现的合成关键点离线评测；在没有摄像头的情况下，也可以回放状态机、运行界面和校准流程。"),
    ("09_closing",
     "AirInk 不是又一个手势演示，而是一层强调可靠、反馈和可校准的空中输入层。本次演示使用合成关键点回放，真实场景测试未纳入本次提交。感谢观看。"),
]

async def synth_chunk(text: str, path: Path) -> None:
    await edge_tts.Communicate(
        text, VOICE, rate=RATE, receive_timeout=120, max_retries=3
    ).save(str(path))

def duration(path: Path) -> float:
    proc = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", proc.stderr)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)

def concat(chunks: list[Path], out: Path) -> None:
    if len(chunks) == 1:
        chunks[0].replace(out)
        return
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in chunks), encoding="utf-8")
    subprocess.run(
        [FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)],
        check=True, capture_output=True, text=True,
    )
    lst.unlink(missing_ok=True)

def main() -> int:
    for name, text in SEGMENTS:
        segdir = OUT / name
        segdir.mkdir(exist_ok=True)
        chunks_text = [c.strip() for c in re.split(r"(?<=[。；])", text) if c.strip()]
        chunk_files = []
        for i, chunk in enumerate(chunks_text):
            path = segdir / f"{i:02d}.mp3"
            if path.exists() and path.stat().st_size > 1000:
                chunk_files.append(path)
                continue
            print("synth", name, i, len(chunk), chunk[:20])
            for attempt in range(3):
                try:
                    asyncio.run(synth_chunk(chunk, path))
                    if path.exists() and path.stat().st_size > 1000:
                        break
                except Exception as exc:
                    print("  retry", attempt + 1, type(exc).__name__, exc)
                    time.sleep(2)
            if not path.exists() or path.stat().st_size <= 1000:
                raise RuntimeError(f" TTS failed: {name} chunk {i}")
            chunk_files.append(path)
        out = OUT / f"{name}.mp3"
        concat(chunk_files, out)
        print(" ->", out, f"{duration(out):.1f}s")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
