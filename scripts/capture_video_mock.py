"""录制模拟桌面演示：真实 HUD 组件 + 合成鼠标剧情 + 模拟光标/文件管理器效果.

输出：docs/video/frames/mock/frame_####.jpg（1920x1080）。
注意：这是合成关键点回放可视化，不是真实 Windows 注入录屏；HUD 本身是应用真实组件。
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("AIRINK_SCREEN", "1920x1080")

REG = "/home/jude/.fonts/NotoSansCJKsc-Regular.otf"
BOLD = "/home/jude/.fonts/NotoSansCJKsc-Bold.otf"
W, H = 1920, 1080


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size)


def rounded_text(d, xy, text, f, fill, radius=12, pad=14, bg=(8, 13, 18, 210)):
    w = d.textlength(text, font=f) + pad * 2
    h = f.size + pad
    x, y = xy
    d.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=bg)
    d.text((x + pad, y + pad // 2 - 2), text, font=f, fill=fill)
    return w, h


def make_background() -> Image.Image:
    img = Image.new("RGB", (W, H), (10, 16, 22))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line((0, y, W, y), fill=(int(13 + 12 * t), int(24 + 16 * t), int(34 + 18 * t)))
    # taskbar
    d.rectangle((0, H - 48, W, H), fill=(11, 18, 26))
    for i, x in enumerate(range(56, 620, 72)):
        d.rounded_rectangle((x, H - 38, x + 48, H - 8), radius=9, fill=(38 + i * 5, 84 + i * 4, 118 + i * 4))
    d.text((W - 210, H - 34), "14:26", font=font(22), fill=(150, 170, 188))
    # window
    d.rounded_rectangle((80, 70, 1840, 990), radius=18, fill=(240, 243, 247), outline=(60, 78, 94), width=2)
    d.rectangle((80, 70, 1840, 126), fill=(28, 39, 52))
    d.rounded_rectangle((80, 70, 1840, 126), radius=18, fill=(28, 39, 52))
    d.rectangle((80, 98, 1840, 126), fill=(28, 39, 52))
    for i, c in enumerate(((238, 92, 92), (238, 188, 78), (78, 198, 120))):
        d.ellipse((104 + i * 26, 90, 118 + i * 26, 104), fill=c)
    d.text((196, 84), "文件资源管理器 — 演示窗口", font=font(23, True), fill=(225, 236, 246))
    # sidebar
    d.rectangle((82, 128, 560, 988), fill=(226, 232, 240))
    d.line((560, 126, 560, 988), fill=(190, 199, 210), width=2)
    for i, name in enumerate(("快速访问", "桌面", "下载", "文档", "项目资料", "回收站")):
        y = 165 + i * 78
        hl = name == "项目资料"
        if hl:
            d.rounded_rectangle((100, y - 8, 540, y + 40), radius=10, fill=(199, 225, 252))
        d.rounded_rectangle((120, y + 2, 152, y + 30), radius=7, fill=(232, 164, 70) if i < 2 else (90, 140, 200))
        d.text((172, y), name, font=font(24), fill=(40, 54, 70))
    # content header
    d.text((590, 148), "项目资料", font=font(28, True), fill=(40, 54, 70))
    d.text((590, 190), "拖拽文件到“提交”文件夹 · 滚轮滚动列表 · 右键打开菜单", font=font(20), fill=(110, 125, 142))
    # scroll bar track
    d.rounded_rectangle((1816, 150, 1824, 960), radius=5, fill=(205, 213, 222))
    # instruction / source label
    d.rounded_rectangle((80, 18, 590, 56), radius=13, fill=(12, 22, 32), outline=(54, 80, 102), width=1)
    d.text((98, 26), "合成关键点回放 · 模拟桌面效果", font=font(20), fill=(251, 146, 60))
    return img


def draw_folder_png(d, cx, cy, label, selected=False):
    w, h = 154, 118
    x0, y0 = cx - w / 2, cy - h / 2
    if selected:
        d.rounded_rectangle((cx - 100, cy - 80, cx + 100, cy + 112), radius=12, fill=(195, 223, 251))
    d.rounded_rectangle((x0 + 4, y0 + 18, x0 + 78, y0 + 42), radius=8, fill=(238, 180, 64))
    d.rounded_rectangle((x0, y0 + 30, x0 + w, y0 + h), radius=14, fill=(246, 194, 80), outline=(214, 158, 54), width=2)
    d.rounded_rectangle((x0 + 10, y0 + 38, x0 + w - 10, y0 + h - 12), radius=10, fill=(252, 212, 112))
    d.text((cx, cy + 82), label, font=font(22), fill=(38, 52, 68), anchor="ma")


def draw_file_png(d, cx, cy, label, dx=0, dy=0, alpha=False):
    w, h = 118, 142
    x0, y0 = cx - w / 2 + dx, cy - h / 2 + dy
    # paper
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=10, fill=(255, 255, 255), outline=(190, 200, 212), width=2)
    d.polygon([(x0 + w - 34, y0), (x0 + w, y0 + 34), (x0 + w - 34, y0 + 34)], fill=(210, 220, 232))
    for i in range(4):
        d.line((x0 + 18, y0 + 55 + i * 18, x0 + w - 18, y0 + 55 + i * 18), fill=(170, 186, 204), width=4)
    d.text((cx + dx, cy + 106 + dy), label, font=font(21), fill=(38, 52, 68), anchor="ma")


def draw_scroll_panel_offset(d, cy, offset):
    # 图标在内容区域内的纵向滚动：只在滚轮事件后偏移，避免与真实坐标脱节
    pass


def cursor_arrow(d, x, y, scale=1.5):
    pts = [(0, 0), (0, 34), (10, 25), (18, 42), (25, 38), (17, 22), (31, 21)]
    shaped = [(x + px * scale, y + py * scale) for px, py in pts]
    d.polygon(shaped, fill=(255, 255, 255), outline=(10, 14, 18))
    d.line(shaped + [shaped[0]], fill=(10, 14, 18), width=3)


def qpix_to_pil(pix):
    from PySide6.QtGui import QImage
    img = pix.toImage().convertToFormat(QImage.Format_RGBA8888)
    w, h = img.width(), img.height()
    buf = img.constBits().tobytes()
    return Image.frombuffer("RGBA", (w, h), buf, "raw", "RGBA", img.bytesPerLine(), 1).copy()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=26.0)
    parser.add_argument("--fps", type=int, default=12)
    args = parser.parse_args()

    from PySide6.QtCore import QObject, QRectF, Signal
    from PySide6.QtWidgets import QApplication

    import airink.ui.hud as hud_module
    from airink.actions.backends import RecordingBackend
    from airink.config import load_config
    from airink.runtime import Runtime
    from airink.ui.hud import Hud
    from airink.ui.theme import apply_theme
    from airink.core.events import EventKind

    # 让 HUD 按 1920x1080 逻辑屏、物理坐标=画面坐标渲染
    hud_module.logical_union = lambda: QRectF(0, 0, 1920, 1080)
    hud_module.physical_to_logical = lambda x, y: (float(x), float(y))

    class Collector(QObject):
        def __init__(self):
            super().__init__()
            self.packets = []
        def on_frame(self, packet):
            self.packets.append(packet)

    app = QApplication([])
    apply_theme(app)
    cfg = load_config(ROOT / "configs" / "default.yaml")
    cfg.tracking.source = "synthetic"
    cfg.tracking.scenario = "mouse_demo"
    cfg.mode = "mouse"
    cfg.auto_profile = False
    cfg.camera.preview = False
    cfg.ui.hud = False
    cfg.security.pause_on_own_window = False
    cfg.security.start_paused = False
    runtime = Runtime(cfg, backend=RecordingBackend())
    collector = Collector()
    runtime.frame_ready.connect(collector.on_frame)

    hud = Hud(runtime, cfg)
    hud.show()
    app.processEvents()

    background = make_background().convert("RGBA")
    content_bg = background.copy()
    # static content icons are drawn per frame; keep a clean background for sidebar/titlebar
    out = ROOT / "docs" / "video" / "frames" / "mock"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("frame_*.*"):
        old.unlink()

    runtime.start()
    # wait for first packets
    t0 = time.monotonic()
    while not collector.packets and time.monotonic() - t0 < 3:
        app.processEvents()
        time.sleep(0.01)
    if not collector.packets:
        print("no packets from runtime")
        return 1
    processed = 0
    drag_active = False
    drag_origin = None
    file_at_dest = False
    scroll_offset = 0.0
    ripples = []
    toasts = []
    menu = None
    menu_until = 0.0
    scroll_until = 0.0
    file_origin = (650, 662)
    folder_open = (1199, 305)
    folder_dest = (1290, 725)
    file_dest = (1290, 700)
    frame_count = 0
    start_capture = time.monotonic()
    next_t = start_capture
    fps = args.fps
    while time.monotonic() - start_capture < args.seconds:
        app.processEvents()
        # consume new packets/events
        while processed < len(collector.packets):
            packet = collector.packets[processed]
            processed += 1
            now_t = packet.timestamp
            for ev in packet.events:
                if ev.kind == EventKind.CLICK:
                    kind = "双击" if ev.meta.get("double") else "左键单击"
                    ripples.append([now_t, ev.x, ev.y, 0.55, "double" if ev.meta.get("double") else "click"])
                    toasts.append([now_t + 1.1, f"动作：{kind}"])
                elif ev.kind == EventKind.RIGHT_CLICK:
                    ripples.append([now_t, ev.x, ev.y, 0.55, "right"])
                    toasts.append([now_t + 1.2, "动作：V 字右键"])
                    menu = (ev.x + 16, ev.y + 10)
                    menu_until = now_t + 1.6
                elif ev.kind == EventKind.LEFT_DOWN:
                    drag_active = True
                    drag_origin = (ev.x, ev.y)
                    file_at_dest = False
                    toasts.append([now_t + 1.2, "动作：开始拖拽"])
                elif ev.kind == EventKind.LEFT_UP:
                    drag_active = False
                    file_at_dest = True
                    toasts.append([now_t + 1.2, "动作：释放拖拽"])
                elif ev.kind == EventKind.WHEEL:
                    scroll_offset = max(-260.0, min(260.0, scroll_offset + ev.value * 0.7))
                    scroll_until = now_t + 0.45
        latest = collector.packets[-1]
        now_t = latest.timestamp
        # draw background copy
        frame = background.copy()
        # content icons (scroll shifted), clipped to the content area
        icon_layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        idraw = ImageDraw.Draw(icon_layer)
        so = scroll_offset
        draw_folder_png(idraw, folder_open[0], folder_open[1] + so, "项目资料", selected=False)
        draw_folder_png(idraw, folder_dest[0], folder_dest[1] + so, "提交")
        # another folder for visual richness
        draw_folder_png(idraw, 1540, 300 + so, "演示素材")
        # file at origin unless being dragged or at destination
        if drag_active:
            # draw dim origin
            draw_file_png(idraw, file_origin[0], file_origin[1] + so, "实验报告.docx")
            draw_file_png(idraw, int(latest.cursor[0]), int(latest.cursor[1]), "实验报告.docx")
        elif file_at_dest:
            # 文件已经移入“提交”文件夹，不再在当前位置显示
            pass
        else:
            draw_file_png(idraw, file_origin[0], file_origin[1] + so, "实验报告.docx")
        crop = icon_layer.crop((560, 215, 1840, 982))
        frame.paste(crop, (560, 215), crop)
        d = ImageDraw.Draw(frame)
        # scroll bar thumb
        if abs(so) > 1 or (now_t < scroll_until):
            d.rounded_rectangle((1816, 165 + (so + 260) * 1.4, 1824, 165 + (so + 260) * 1.4 + 160), radius=5, fill=(120, 145, 170))
        # ripples
        ripples = [r for r in ripples if now_t - r[0] <= r[3]]
        for r in ripples:
            age = now_t - r[0]
            ratio = max(0.0, min(1.0, age / r[3]))
            rad = 18 + 46 * ratio
            alpha = int(210 * (1 - ratio))
            col = (56, 189, 248, alpha) if r[4] != "right" else (251, 146, 60, alpha)
            overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.ellipse((r[1] - rad, r[2] - rad, r[1] + rad, r[2] + rad), outline=col, width=5)
            frame = Image.alpha_composite(frame, overlay)
            d = ImageDraw.Draw(frame)
        # context menu
        if menu is not None and now_t < menu_until:
            mx, my = menu
            mw, mh = 205, 186
            overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.rounded_rectangle((mx + 4, my + 6, mx + mw + 4, my + mh + 6), radius=10, fill=(0, 0, 0, 90))
            od.rounded_rectangle((mx, my, mx + mw, my + mh), radius=10, fill=(250, 251, 253, 250), outline=(160, 170, 180, 255), width=1)
            for i, item in enumerate(("打开", "复制", "删除", "属性")):
                od.text((mx + 20, my + 13 + i * 42), item, font=font(22), fill=(35, 48, 62))
            frame = Image.alpha_composite(frame, overlay)
            d = ImageDraw.Draw(frame)
        # toast (latest)
        toasts = [t for t in toasts if now_t <= t[0]]
        if toasts:
            text = toasts[-1][1]
            toast_font = font(26, True)
            tw_ = d.textlength(text, font=toast_font) + 28
            rounded_text(d, ((W - tw_) / 2, 22), text, toast_font, (251, 146, 60))
        # HUD overlay (real widget)
        hud._packet = latest
        hud_img = qpix_to_pil(hud.grab())
        frame = Image.alpha_composite(frame, hud_img)
        d = ImageDraw.Draw(frame)
        # cursor arrow
        cx, cy = int(latest.cursor[0]), int(latest.cursor[1])
        cursor_arrow(d, cx, cy)
        # save
        out_path = out / f"frame_{frame_count:04d}.jpg"
        frame.convert("RGB").save(out_path, quality=92)
        frame_count += 1
        target = start_capture + frame_count / fps
        sleep = target - time.monotonic()
        if sleep > 0:
            time.sleep(sleep)
        if frame_count % 30 == 0:
            print("mock", frame_count, "elapsed", round(time.monotonic() - start_capture, 1))
    runtime.stop()
    print("done mock", frame_count, "frames, real elapsed", round(time.monotonic() - start_capture, 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
