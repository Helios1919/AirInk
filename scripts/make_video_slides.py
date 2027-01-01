"""生成演示视频静态幻灯片（1920x1080）."""
from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "images"
OUT = ROOT / "docs" / "video" / "slides"
OUT.mkdir(parents=True, exist_ok=True)
REG = "/home/jude/.fonts/NotoSansCJKsc-Regular.otf"
BOLD = "/home/jude/.fonts/NotoSansCJKsc-Bold.otf"
W, H = 1920, 1080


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


def draw_text(d, xy, text, f, fill, maxw=None, spacing=12, align="left", anchor="la"):
    x, y = xy
    if maxw is None:
        d.text((x, y), text, font=f, fill=fill, anchor=anchor)
        return y + f.size + spacing
    lines = wrap(text, f, maxw, d)
    for line in lines:
        if align == "center":
            w = d.textlength(line, font=f)
            d.text((x + (maxw - w) / 2, y), line, font=f, fill=fill)
        else:
            d.text((x, y), line, font=f, fill=fill)
        y += f.size + spacing
    return y


def bg(title=None, subtitle=None, accent=(56, 189, 248)):
    img = Image.new("RGB", (W, H), (9, 14, 19))
    d = ImageDraw.Draw(img)
    # vertical gradient
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(9 + 8 * t), int(14 + 10 * t), int(19 + 14 * t)))
    # subtle glows
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse((W * 0.55, -H * 0.25, W * 1.15, H * 0.45), fill=(30, 100, 150, 26))
    od.ellipse((-W * 0.25, H * 0.55, W * 0.35, H * 1.2), fill=(140, 70, 30, 22))
    overlay = overlay.filter(ImageFilter.GaussianBlur(110))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    # top accent line
    d.rectangle((0, 0, W, 6), fill=accent)
    if title:
        d.text((88, 64), title, font=font(64, True), fill=(244, 250, 255))
    if subtitle:
        d.text((92, 150), subtitle, font=font(28), fill=(140, 168, 190))
    # footer
    d.text((88, H - 58), "AirInk 隔空绘控 · 合成关键点回放演示", font=font(21), fill=(118, 142, 164))
    return img, d


def rounded_paste(base, im, box, radius=22, border=(38, 61, 82), shadow=True):
    x, y, w, h = box
    im = im.convert("RGB")
    scale = min(w / im.width, h / im.height)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    ox = x + (w - im.width) // 2
    oy = y + (h - im.height) // 2
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rounded_rectangle((ox - 6, oy + 8, ox + im.width + 6, oy + im.height + 18), radius=radius, fill=(0, 0, 0, 150))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        base.alpha_composite(sh) if base.mode == "RGBA" else None
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=radius, fill=255)
    base.paste(im, (ox, oy), mask)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((ox, oy, ox + im.width, oy + im.height), radius=radius, outline=border, width=3)
    return ox, oy, im.width, im.height


def pill(d, x, y, text, color, size=24, pad=16):
    f = font(size, True)
    w = d.textlength(text, font=f) + pad * 2
    d.rounded_rectangle((x, y, x + w, y + size + pad * 1.4), radius=(size + pad) // 2, fill=(15, 26, 37), outline=color, width=2)
    d.text((x + pad, y + pad * 0.45), text, font=f, fill=color)
    return x + w


def make_title():
    img, d = bg()
    # big soft rings
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for r, a in ((380, 28), (560, 20), (760, 14)):
        od.ellipse((W / 2 - r, H / 2 - r + 30, W / 2 + r, H / 2 + r + 30), outline=(56, 189, 248, a), width=3)
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)
    icon = Image.open(ROOT / "assets" / "icon.png").convert("RGBA").resize((150, 150), Image.LANCZOS)
    img.paste(icon, ((W - 150) // 2, 190), icon)
    d.text((W / 2, 390), "AirInk 隔空绘控", font=font(100, True), fill=(248, 251, 255), anchor="ma")
    d.text((W / 2, 540), "基于 MediaPipe 的 Windows 隔空鼠标与绘画交互系统", font=font(32), fill=(159, 187, 208), anchor="ma")
    d.text((W / 2, 618), "放下鼠标，隔空也能点、拖、写、画。", font=font(30), fill=(251, 146, 60), anchor="ma")
    d.rounded_rectangle((W / 2 - 410, 726, W / 2 + 410, 730), radius=2, fill=(45, 70, 90))
    d.text((W / 2, 776), "Python 课程设计 · 隔空绘控组", font=font(30), fill=(130, 155, 176), anchor="ma")
    d.text((W / 2, 836), "Python · MediaPipe · OpenCV · PySide6 · ctypes / SendInput", font=font(25), fill=(104, 128, 150), anchor="ma")
    img.save(OUT / "01_title.png")


def make_problem():
    img, d = bg("不是又一个手势 Demo", "现有手势鼠标的六个工程问题", accent=(251, 146, 60))
    cards = [
        ("01", "误触", "捏合阈值单一\n自然挥手也会触发"),
        ("02", "疲劳", "手一直举着\n无法方便地换位"),
        ("03", "无反馈", "不知道识别到了什么\n是否即将触发"),
        ("04", "不能画", "缺少落笔 / 抬笔 / 笔压\n连续输入语义"),
        ("05", "不通用", "参数固定\n换 DPI / 多屏就偏"),
        ("06", "难验证", "只有现场演示\n没有可复现的评测"),
    ]
    x0, y0 = 88, 250
    cw, ch, gap = 560, 230, 28
    for i, (num, title, desc) in enumerate(cards):
        x = x0 + (i % 3) * (cw + gap)
        y = y0 + (i // 3) * (ch + gap)
        d.rounded_rectangle((x, y, x + cw, y + ch), radius=20, fill=(14, 25, 36), outline=(32, 50, 68), width=2)
        d.text((x + 26, y + 22), num, font=font(46, True), fill=(251, 146, 60))
        d.text((x + 110, y + 26), title, font=font(40, True), fill=(235, 244, 252))
        draw_text(d, (x + 26, y + 100), desc, font(27), (150, 176, 197), maxw=cw - 52, spacing=10)
    d.text((88, H - 130), "AirInk 的解法：把误触、疲劳、反馈、绘画、校准与验证，变成一等功能。", font=font(29), fill=(189, 211, 228))
    img.save(OUT / "02_problem.png")


def make_settings():
    img, d = bg("配置 · Profile · 反馈", "阈值、热键、HUD 与前景应用自动切换", accent=(56, 189, 248))
    base = img.convert("RGBA")
    im1 = Image.open(IMG / "05_input.png")
    im2 = Image.open(IMG / "04_modes_profiles.png")
    b1 = rounded_paste(base, im1, (70, 225, 860, 600))
    b2 = rounded_paste(base, im2, (990, 225, 860, 600))
    d = ImageDraw.Draw(base)
    d.text((b1[0], b1[1] + b1[3] + 18), "输入源 · 平滑 · HUD · 安全 · 热键", font=font(27), fill=(160, 185, 205))
    d.text((b2[0], b2[1] + b2[3] + 18), "鼠标 / 绘画模式 · Profile 表 · 自动切换", font=font(27), fill=(160, 185, 205))
    d.text((88, 905), "配置保存在 %APPDATA%\\AirInk\\config.yaml；可恢复默认、可导出交付。", font=font(24), fill=(120, 146, 168))
    base.convert("RGB").save(OUT / "03_settings.png")


def make_architecture():
    img, d = bg("分层架构与线程模型", "采集 → 感知/决策 → 输入执行 / 画板 / HUD", accent=(56, 189, 248))
    arch = Image.open(IMG / "00_architecture.png").convert("RGB")
    base = img.convert("RGBA")
    # hide the duplicate title inside arch by cropping top 96 px
    arch2 = arch.crop((0, 96, arch.width, arch.height))
    b = rounded_paste(base, arch2, (60, 200, 1800, 820), radius=14, border=(30, 50, 68), shadow=False)
    base.convert("RGB").save(OUT / "04_architecture.png")


def make_metrics():
    img, d = bg("工程验证与离线评测", "54 个自动化用例 + 可复现的合成关键点评测", accent=(52, 211, 153))
    cards = [
        ("54", "pytest 用例通过", "特征 / 状态机 / 校准 / 配置 / 执行器 / UI"),
        ("100%", "合成姿态分类（σ=0.002）", "600 个样本；σ=0.006 时为 97.8%"),
        ("0.04 ms", "单帧算法耗时中位数", "特征 + 映射 + 平滑 + 状态机"),
        ("6.87 px", "校准中心误差均值（σ=0.002）", "1920×1080 目标屏，4 点拟合"),
    ]
    x0, y0 = 88, 270
    cw, ch, gap = 418, 270, 24
    for i, (value, label, hint) in enumerate(cards):
        x = x0 + i * (cw + gap)
        d.rounded_rectangle((x, y0, x + cw, y0 + ch), radius=22, fill=(14, 25, 36), outline=(32, 50, 68), width=2)
        d.text((x + 28, y0 + 30), value, font=font(62, True), fill=(52, 211, 153))
        d.text((x + 28, y0 + 115), label, font=font(28, True), fill=(232, 242, 251))
        draw_text(d, (x + 28, y0 + 165), hint, font(21), (130, 155, 176), maxw=cw - 56, spacing=8)
    d.rounded_rectangle((88, 610, 1832, 850), radius=22, fill=(12, 22, 32), outline=(28, 48, 66), width=2)
    lines = [
        "mouse_demo：click×2（含双击标记）、drag×1、right-click×1、双向滚动",
        "draw_demo：2 段完整笔迹、196 个压力事件、右键调色菜单",
        "MediaPipe 空白/噪声帧推理冒烟：约 10–20 ms/帧（CPU / XNNPACK）",
        "合成评测不代表真人手部成功率；真机验收流程见实验报告附录 C",
    ]
    for i, line in enumerate(lines):
        d.text((116, 640 + i * 48), "• " + line, font=font(25), fill=(169, 194, 214))
    img.save(OUT / "05_metrics.png")


def make_safety():
    img, d = bg("安全闭环", "宁可漏检，不可误触；任何动作都能立即停下", accent=(248, 113, 113))
    base = img.convert("RGBA")
    hud = Image.open(IMG / "13_hud_paused_desktop.png")
    b = rounded_paste(base, hud, (850, 220, 940, 620), radius=16)
    d = ImageDraw.Draw(base)
    items = [
        ("启动默认暂停", "需点击“启用输入”或热键才注入"),
        ("张开手掌", "保持约 150ms，立即抬键并暂停"),
        ("手部丢失", "超过 250ms 自动抬键并冻结光标"),
        ("本窗口聚焦", "状态机挂起，不向系统注入"),
        ("急停热键", "Ctrl+Alt+Q；恢复必须手动"),
    ]
    y = 240
    for title, desc in items:
        d.rounded_rectangle((88, y, 800, y + 122), radius=16, fill=(14, 25, 36), outline=(36, 52, 68), width=2)
        d.text((112, y + 18), title, font=font(32, True), fill=(255, 190, 190))
        d.text((112, y + 68), desc, font=font(23), fill=(160, 178, 194))
        y += 138
    base.convert("RGB").save(OUT / "06_safety.png")


def make_hud():
    img, d = bg("反馈式 HUD", "让识别状态、确认进度与笔压变得可见", accent=(56, 189, 248))
    base = img.convert("RGBA")
    hud = Image.open(IMG / "11_hud_mouse_desktop.png")
    b = rounded_paste(base, hud, (880, 230, 980, 640), radius=16)
    d = ImageDraw.Draw(base)
    bullets = [
        ("光标环", "鼠标模式蓝色 / 绘画模式橙色"),
        ("进度环", "V 字右键确认、张开手掌暂停"),
        ("笔压弧", "绘画模式 0–100% 压力反馈"),
        ("模式徽标", "模式、手势、FPS 与输入源"),
        ("暂停与丢失", "顶部提示原因，全屏边缘红色告警"),
        ("穿透与不抢焦点", "WS_EX_TRANSPARENT / NOACTIVATE"),
    ]
    y = 250
    for i, (title, desc) in enumerate(bullets):
        d.rounded_rectangle((88, y, 800, y + 104), radius=15, fill=(14, 25, 36), outline=(32, 50, 68), width=2)
        d.text((112, y + 15), title, font=font(29, True), fill=(125, 211, 252))
        draw_text(d, (112, y + 57), desc, font(21), (150, 174, 194), maxw=660, spacing=6)
        y += 116
    base.convert("RGB").save(OUT / "10_hud.png")


def make_calibration_dpi():
    img, d = bg("坐标：从摄像头到屏幕", "四点拟合 + 中心校验 + Per-Monitor V2 DPI 感知", accent=(251, 146, 60))
    base = img.convert("RGBA")
    cal = Image.open(IMG / "10_calibration_result.png")
    b = rounded_paste(base, cal, (70, 230, 700, 650), radius=16)
    d = ImageDraw.Draw(base)
    # flow boxes on right
    x = 840
    y = 270
    boxes = [
        ("归一化指尖坐标", "(x, y) ∈ [0,1]"),
        ("单应矩阵 H（4 角点）", "src → dst 透视变换"),
        ("屏幕物理像素", "SendInput / 校准坐标系"),
        ("Qt 逻辑坐标", "HUD / 画板绘制时换算"),
    ]
    for i, (t, s) in enumerate(boxes):
        d.rounded_rectangle((x, y, x + 900, y + 110), radius=16, fill=(14, 25, 36), outline=(56, 189, 248) if i < 3 else (251, 146, 60), width=2)
        d.text((x + 26, y + 18), t, font=font(30, True), fill=(236, 244, 252))
        d.text((x + 26, y + 64), s, font=font(22), fill=(144, 168, 188))
        if i < 3:
            d.line((x + 450, y + 110, x + 450, y + 136), fill=(56, 189, 248), width=4)
            d.polygon([(x + 450, y + 142), (x + 440, y + 128), (x + 460, y + 128)], fill=(56, 189, 248))
        y += 152
    d.rounded_rectangle((840, 890, 1740, 1000), radius=14, fill=(16, 27, 38), outline=(36, 58, 76), width=1)
    d.text((866, 912), "中心点只用于校验：σ=0.002 时平均误差 6.87 px（1920×1080）", font=font(24), fill=(158, 190, 212))
    d.text((866, 954), "本机 200% 缩放：3120×2080 物理 → 1560×1040 逻辑", font=font(24), fill=(158, 190, 212))
    base.convert("RGB").save(OUT / "07_calibration_dpi.png")


def make_closing():
    img, d = bg()
    icon = Image.open(ROOT / "assets" / "icon.png").convert("RGBA").resize((110, 110), Image.LANCZOS)
    img.paste(icon, (88, 218), icon)
    d = ImageDraw.Draw(img)
    d.text((88, 360), "AirInk 隔空绘控", font=font(86, True), fill=(247, 251, 255))
    d.text((90, 480), "双模式 · 防误触 · 反馈 · 可校准", font=font(34), fill=(251, 146, 60))
    d.text((90, 600), "下一步", font=font(32, True), fill=(159, 187, 208))
    for i, line in enumerate((
        "Windows 真机真人手部测试与量化评测",
        "Paint / Krita 外部软件绘制验收",
        "PyInstaller 打包与干净机器验证",
    )):
        d.text((110, 660 + i * 54), "• " + line, font=font(28), fill=(185, 205, 222))
    d.text((90, 870), "感谢观看 · AirInk 隔空绘控", font=font(30), fill=(120, 146, 168))
    img.save(OUT / "08_closing.png")


def make_mouse_intro():
    img, d = bg("鼠标模式：识别端", "合成关键点回放；预览、手势与事件日志同步", accent=(56, 189, 248))
    base = img.convert("RGBA")
    shot = Image.open(IMG / "01_overview.png")
    rounded_paste(base, shot, (120, 210, 1680, 800), radius=20)
    base.convert("RGB").save(OUT / "09_mouse_intro.png")


if __name__ == "__main__":
    make_title()
    make_problem()
    make_settings()
    make_architecture()
    make_metrics()
    make_hud()
    make_safety()
    make_calibration_dpi()
    make_closing()
    make_mouse_intro()
    for p in sorted(OUT.glob("*.png")):
        print(p.name, Image.open(p).size)
