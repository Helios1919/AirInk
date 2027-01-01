"""将采集的真实界面帧、静态幻灯片与旁白合成为演示视频."""
from __future__ import annotations
import subprocess, sys, time
from pathlib import Path
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
VID = ROOT / "docs" / "video"
SLIDES = VID / "slides"
FRAMES = VID / "frames"
AUDIO = VID / "audio"
BUILD = VID / "build"
BUILD.mkdir(parents=True, exist_ok=True)
FF = imageio_ffmpeg.get_ffmpeg_exe()
SIZE = "1920x1080"
FPS = 30
VOPTS = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-r", str(FPS), "-an"]


def run(cmd, desc="") -> None:
    print(">>", desc or " ".join(map(str, cmd[:5])))
    t0 = time.time()
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        print(proc.stdout[-4000:])
        print(proc.stderr[-4000:])
        raise RuntimeError(desc or "ffmpeg failed")
    print("   done", round(time.time() - t0, 1), "s")


def duration(path: Path) -> float:
    p = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True)
    import re
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", p.stderr)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def image_clip(image: Path, dur: float, out: Path) -> None:
    run([FF, "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(image), "-t", f"{dur:.3f}",
         "-vf", f"scale={SIZE},setsar=1,format=yuv420p", *VOPTS, str(out)], f"image {image.name} {dur:.2f}s")


def frames_clip(frames: Path, pattern: str, in_fps: float, dur: float, out: Path, vf_extra: str = "", input_fmt: str = "jpg") -> None:
    vf = (vf_extra + "," if vf_extra else "") + f"fps={FPS},format=yuv420p"
    run([FF, "-y", "-framerate", str(in_fps), "-i", str(frames / pattern), "-t", f"{dur:.3f}",
         "-vf", vf, *VOPTS, str(out)], f"frames {frames.name} {dur:.2f}s")


def window_clip(frames: Path, in_fps: float, dur: float, out: Path, bg: Path, slow: float | None = None) -> None:
    if slow is None:
        slow = 1.0
    pts = f",setpts={slow:.4f}*PTS" if abs(slow - 1.0) > 1e-6 else ""
    fc = (
        f"[1:v]scale=1480:-1{pts}[win];"
        "[0:v][win]overlay=220:90:shortest=1,fps=30,format=yuv420p[v]"
    )
    run([FF, "-y", "-loop", "1", "-framerate", "30", "-i", str(bg),
         "-framerate", str(in_fps), "-i", str(frames / "frame_%04d.png"),
         "-filter_complex", fc, "-map", "[v]", "-t", f"{dur:.3f}", *VOPTS, str(out)],
        f"window {frames.name} {dur:.2f}s")


def calibr_clip(out: Path, dur: float) -> None:
    # 106 帧按 12fps 播放约 8.83s，再冻结最后一帧补足
    fc = f"tpad=stop_mode=clone:stop_duration=9,fps={FPS},format=yuv420p"
    run([FF, "-y", "-framerate", "12", "-i", str(FRAMES / "calibration" / "frame_%04d.png"),
         "-vf", fc, "-t", f"{dur:.3f}", *VOPTS, str(out)], f"calibration {dur:.2f}s")


def concat_visual(files: list[Path], out: Path) -> None:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in files), encoding="utf-8")
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], f"concat {out.name}")


def mux_audio(visual: Path, audio: Path, out: Path, dur: float) -> None:
    run([FF, "-y", "-i", str(visual), "-i", str(audio), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
         "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out)], f"mux {out.name}")


def make_visuals():
    # 01 title
    image_clip(SLIDES / "01_title.png", 16.63, BUILD / "v01.mp4")
    # 02 animated problem
    frames_clip(FRAMES / "problem", "frame_%04d.jpg", 12, 30.14, BUILD / "v02.mp4")
    # 03 overview + mock
    window_clip(FRAMES / "overview", 12, 9.583, BUILD / "v03a.mp4", SLIDES / "bg_recognition.png")
    frames_clip(FRAMES / "mock", "frame_%04d.jpg", 15, 25.917, BUILD / "v03b.mp4")
    concat_visual([BUILD / "v03a.mp4", BUILD / "v03b.mp4"], BUILD / "v03.mp4")
    # 04 safety slide
    image_clip(SLIDES / "06_safety.png", 26.62, BUILD / "v04.mp4")
    # 05 calibration + dpi slide
    calibr_clip(BUILD / "v05a.mp4", 16.10)
    image_clip(SLIDES / "07_calibration_dpi.png", 11.24, BUILD / "v05b.mp4")
    concat_visual([BUILD / "v05a.mp4", BUILD / "v05b.mp4"], BUILD / "v05.mp4")
    # 06 canvas slow motion
    window_clip(FRAMES / "canvas", 12, 24.10, BUILD / "v06.mp4", SLIDES / "bg_canvas.png", slow=24.10 / (127 / 12))
    # 07 settings + HUD
    image_clip(SLIDES / "03_settings.png", 15.36, BUILD / "v07a.mp4")
    image_clip(SLIDES / "10_hud.png", 12.98, BUILD / "v07b.mp4")
    concat_visual([BUILD / "v07a.mp4", BUILD / "v07b.mp4"], BUILD / "v07.mp4")
    # 08 architecture + metrics + overview
    image_clip(SLIDES / "04_architecture.png", 18.44, BUILD / "v08a.mp4")
    image_clip(SLIDES / "05_metrics.png", 6.38, BUILD / "v08b.mp4")
    window_clip(FRAMES / "overview", 12, 6.14, BUILD / "v08c.mp4", SLIDES / "bg_recognition.png")
    concat_visual([BUILD / "v08a.mp4", BUILD / "v08b.mp4", BUILD / "v08c.mp4"], BUILD / "v08.mp4")
    # 09 closing
    image_clip(SLIDES / "08_closing.png", 15.36, BUILD / "v09.mp4")


def make_segments():
    specs = [
        ("01_title", "v01.mp4", 16.63),
        ("02_problem", "v02.mp4", 30.14),
        ("03_mouse", "v03.mp4", 35.50),
        ("04_safety", "v04.mp4", 26.62),
        ("05_calibration", "v05.mp4", 27.34),
        ("06_canvas", "v06.mp4", 24.10),
        ("07_profiles", "v07.mp4", 28.34),
        ("08_architecture", "v08.mp4", 30.96),
        ("09_closing", "v09.mp4", 15.36),
    ]
    for name, visual, dur in specs:
        mux_audio(BUILD / visual, AUDIO / f"{name}.mp3", BUILD / f"seg_{name}.mp4", dur)


def finalize():
    specs = ["01_title", "02_problem", "03_mouse", "04_safety", "05_calibration", "06_canvas", "07_profiles", "08_architecture", "09_closing"]
    lst = BUILD / "segments.txt"
    lst.write_text("".join(f"file '{(BUILD / f'seg_{n}.mp4').as_posix()}'\n" for n in specs), encoding="utf-8")
    final = VID / "AirInk_隔空绘控组_演示视频.mp4"
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(final)], "final concat")
    print("FINAL", final, "duration", round(duration(final), 2), "s")
    # 输出时间线
    for n in specs:
        p = BUILD / f"seg_{n}.mp4"
        print(n, round(duration(p), 2))


if __name__ == "__main__":
    make_visuals()
    make_segments()
    finalize()
