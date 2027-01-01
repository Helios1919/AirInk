"""生成问题陈述动画帧（卡片按旁白节奏出现）."""
from __future__ import annotations
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "video" / "frames" / "problem"
OUT.mkdir(parents=True, exist_ok=True)
REG = "/home/jude/.fonts/NotoSansCJKsc-Regular.otf"
BOLD = "/home/jude/.fonts/NotoSansCJKsc-Bold.otf"
W, H = 1920, 1080
DURATION = 30.13
FPS = 12
REVEALS = [0.1, 10.82, 13.36, 16.43, 22.21, 25.26]
BANNER_AT = 25.26


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size)


def wrap(text, f, maxw, draw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=f) <= maxw:
                cur += ch
            else:
                lines.append(cur)
                cur = ch
        lines.append(cur)
    return lines


def make_bg():
    img = Image.new("RGB", (W, H), (9, 14, 19))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line((0, y, W, y), fill=(int(9 + 8 * t), int(14 + 10 * t), int(19 + 14 * t)))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse((W * 0.55, -H * 0.25, W * 1.15, H * 0.45), fill=(30, 100, 150, 26))
    od.ellipse((-W * 0.25, H * 0.55, W * 0.35, H * 1.2), fill=(140, 70, 30, 22))
    overlay = overlay.filter(ImageFilter.GaussianBlur(110))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 6), fill=(251, 146, 60))
    d.text((88, 64), "不是又一个手势 Demo", font=font(64, True), fill=(244, 250, 255))
    d.text((92, 150), "现有手势鼠标的六个工程问题", font=font(28), fill=(140, 168, 190))
    d.text((88, H - 58), "AirInk 隔空绘控 · 合成关键点回放演示", font=font(21), fill=(118, 142, 164))
    return img


def draw_card(img, card, alpha=1.0):
    num, title, desc, pos = card
    x0, y0 = pos
    cw, ch, gap = 560, 230, 28
    # render on transparent layer then blend
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = x0
    y = y0
    d.rounded_rectangle((x, y, x + cw, y + ch), radius=20, fill=(14, 25, 36, 255), outline=(32, 50, 68, 255), width=2)
    d.text((x + 26, y + 22), num, font=font(46, True), fill=(251, 146, 60, 255))
    d.text((x + 110, y + 26), title, font=font(40, True), fill=(235, 244, 252, 255))
    ty = y + 100
    for line in wrap(desc, font(27), cw - 52, d):
        d.text((x + 26, ty), line, font=font(27), fill=(150, 176, 197, 255))
        ty += 37
    if alpha < 1.0:
        layer.putalpha(layer.getchannel("A").point(lambda a: int(a * alpha)))
    img.alpha_composite(layer)


def main():
    base = make_bg().convert("RGBA")
    cards = [
        ("01", "误触", "捏合阈值单一\n自然挥手也会触发"),
        ("02", "疲劳", "手一直举着\n无法方便地换位"),
        ("03", "无反馈", "不知道识别到了什么\n是否即将触发"),
        ("04", "不能画", "缺少落笔 / 抬笔 / 笔压\n连续输入语义"),
        ("05", "不通用", "参数固定\n换 DPI / 多屏就偏"),
        ("06", "难验证", "只有现场演示\n没有可复现的评测"),
    ]
    positions = []
    x0, y0, cw, ch, gap = 88, 250, 560, 230, 28
    for i in range(6):
        positions.append((x0 + (i % 3) * (cw + gap), y0 + (i // 3) * (ch + gap)))
    for old in OUT.glob("frame_*.*"):
        old.unlink()
    n = int(math.ceil(DURATION * FPS))
    for fi in range(n):
        t = fi / FPS
        img = base.copy()
        d = ImageDraw.Draw(img)
        for i, ((num, title, desc), pos) in enumerate(zip(cards, positions)):
            since = t - REVEALS[i]
            if since < 0:
                continue
            alpha = min(1.0, since / 0.45)
            draw_card(img, (num, title, desc, pos), alpha)
        if t >= BANNER_AT:
            a = min(1.0, (t - BANNER_AT) / 0.5)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            ld.rounded_rectangle((88, 800, 1832, 884), radius=16, fill=(20, 33, 46, 235), outline=(251, 146, 60, 230), width=2)
            ld.text((120, 817), "AirInk 的解法：把误触、疲劳、反馈、绘画、校准与验证，变成一等功能。", font=font(30, True), fill=(245, 226, 200, 255))
            if a < 1.0:
                layer.putalpha(layer.getchannel("A").point(lambda x: int(x * a)))
            img.alpha_composite(layer)
        img.convert("RGB").save(OUT / f"frame_{fi:04d}.jpg", quality=93)
    print("done problem", n, "frames", DURATION, "s")


if __name__ == "__main__":
    main()
