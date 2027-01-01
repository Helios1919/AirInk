"""生成系统架构图（docs/images/00_architecture.png）."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "00_architecture.png"
REG = "/home/jude/.fonts/NotoSansCJKsc-Regular.otf"
BOLD = "/home/jude/.fonts/NotoSansCJKsc-Bold.otf"


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size)


def main():
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), (9, 14, 19))
    d = ImageDraw.Draw(img)

    def tw(text, f):
        return d.textlength(text, font=f)

    def box(x, y, w, h, title, sub="", col=(56, 189, 248), fill=(14, 25, 36), title_size=21, sub_size=14):
        d.rounded_rectangle((x, y, x + w, y + h), radius=14, fill=fill, outline=col, width=2)
        ft, fs = font(title_size, True), font(sub_size)
        ty = y + 15
        for line in title.split("\n"):
            d.text((x + w / 2 - tw(line, ft) / 2, ty), line, font=ft, fill=(232, 242, 251))
            ty += 27
        sy = ty + 2
        for line in sub.split("\n"):
            d.text((x + w / 2 - tw(line, fs) / 2, sy), line, font=fs, fill=(142, 166, 187))
            sy += 22

    def arrow(x1, y1, x2, y2, col=(56, 189, 248), w=3):
        d.line((x1, y1, x2, y2), fill=col, width=w)
        ang = math.atan2(y2 - y1, x2 - x1)
        L = 11
        for da in (2.65, -2.65):
            d.line((x2, y2, x2 + L * math.cos(ang + da), y2 + L * math.sin(ang + da)), fill=col, width=w)

    d.text((40, 22), "AirInk 隔空绘控 · 系统架构", font=font(34, True), fill=(244, 249, 254))
    d.text((40, 68), "最新帧优先 · 本地处理 · 物理像素坐标 · 默认暂停 · 所有按键成对释放", font=font(16), fill=(145, 170, 190))
    legend = [
        ("感知/决策", (56, 189, 248)),
        ("交互/界面", (251, 146, 60)),
        ("执行/注入", (52, 211, 153)),
        ("安全", (248, 113, 113)),
        ("横切/数据", (120, 160, 190)),
    ]
    x = 850
    for t, c in legend:
        d.rounded_rectangle((x, 28, x + tw(t, font(13)) + 20, 56), radius=14, fill=(14, 25, 36), outline=c, width=1)
        d.text((x + 10, 34), t, font=font(13), fill=c)
        x += tw(t, font(13)) + 32
    d.text((40, 110), "① 输入层", font=font(16, True), fill=(110, 140, 165))
    box(300, 100, 420, 92, "摄像头（OpenCV / DirectShow）", "镜像 · 1280×720@30fps · 只保留最新帧")
    box(800, 100, 500, 92, "合成演示 / 关键点回放", "Storyboard · JSONL · 与摄像头共用状态机")
    d.line((510, 192, 510, 225), fill=(56, 189, 248), width=3)
    d.line((1050, 192, 1050, 225), fill=(56, 189, 248), width=3)
    d.line((225, 225, 1050, 225), fill=(56, 189, 248), width=3)
    arrow(225, 225, 225, 282)
    d.rounded_rectangle((40, 240, 1560, 395), radius=18, fill=(12, 21, 31), outline=(28, 48, 66), width=2)
    d.text((60, 250), "② 感知与决策层（单线程循环；只处理最新帧）", font=font(15, True), fill=(110, 140, 165))
    chain = [
        (60, "MediaPipe", "HandLandmarker (VIDEO)\n21 点 · 本地模型", (56, 189, 248)),
        (410, "特征与姿态", "掌长归一化 · 角度/距离\n点指/捏合/V/双指/掌/拳", (56, 189, 248)),
        (760, "校准 · 映射 · 平滑", "5 点单应矩阵 · 舒适区\nOne Euro / EMA", (251, 146, 60)),
        (1110, "手势状态机", "HOVER/CLICK/DRAG\nRIGHT/SCROLL/PEN/PAUSE", (251, 146, 60)),
    ]
    for i, (x, t, s, c) in enumerate(chain):
        box(x, 282, 330, 98, t, s, col=c, title_size=20, sub_size=13)
        if i < 3:
            arrow(x + 330, 331, x + 347, 331)
    d.line((1275, 380, 1275, 418), fill=(251, 146, 60), width=3)
    d.line((1275, 418, 210, 418), fill=(251, 146, 60), width=3)
    arrow(210, 418, 210, 452, col=(251, 146, 60))
    d.text((40, 430), "③ 执行层", font=font(16, True), fill=(110, 140, 165))
    box(60, 452, 300, 95, "输入执行器", "PointerEvent 分发\n抑制注入 / 急停补齐 up", col=(52, 211, 153), title_size=20, sub_size=13)
    d.line((210, 547, 210, 575), fill=(52, 211, 153), width=3)
    d.line((210, 575, 1315, 575), fill=(52, 211, 153), width=3)
    for xx in (635, 975, 1315):
        arrow(xx, 575, xx, 547, col=(52, 211, 153))
    box(480, 452, 310, 95, "Windows 输入注入", "SendInput · 鼠标/滚轮/按键\nDPI 感知 · 本窗口聚焦暂停", col=(52, 211, 153), title_size=20, sub_size=13)
    box(820, 452, 310, 95, "自有画板", "QPainter · 笔压笔宽\n撤销/重做 · 导出 PNG", col=(251, 146, 60), title_size=20, sub_size=13)
    box(1160, 452, 310, 95, "悬浮 HUD", "光标环/进度环/笔压弧\n透明穿透 · 不抢焦点", col=(251, 146, 60), title_size=20, sub_size=13)
    d.text((40, 610), "④ 横切关注点", font=font(16, True), fill=(110, 140, 165))
    cross = [
        (60, "配置与 Profile（YAML）", "阈值/平滑/热键/模式\n进程名 → 鼠标或绘画", (120, 160, 190)),
        (430, "安全闭环", "张手暂停 · 丢失抬键\n急停 · 启动默认暂停", (248, 113, 113)),
        (800, "校准与 DPI", "物理像素 · Per-Monitor V2\n中心点校验误差", (56, 189, 248)),
        (1170, "诊断与日志", "FPS/推理/延迟/事件\n不保存摄像头画面", (120, 160, 190)),
    ]
    for x, t, s, c in cross:
        box(x, 650, 330, 100, t, s, col=c, title_size=19, sub_size=13)
    d.rounded_rectangle((60, 790, 1540, 835), radius=12, fill=(12, 22, 32), outline=(24, 40, 55), width=1)
    d.text((80, 800), "线程：采集/推理（MediaPipe） | 状态机 + 注入（同一循环） | UI 主线程（PySide6） | 全局热键线程（RegisterHotKey）", font=font(15), fill=(158, 182, 203))
    d.text((40, 858), "图中不展开 P2 实验（原生 PEN 注入、自定义手势学习）与 P1 可选项；安全策略以红框标注。", font=font(13), fill=(105, 130, 150))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    main()
