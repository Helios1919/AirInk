"""生成实验报告与提交文档 DOCX（python-docx）.

用法：python scripts/build_docs.py
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
REPORT_MD = ROOT / "docs" / "report" / "experiment_report.md"
REPORT_DOCX = ROOT / "docs" / "report" / "AirInk_隔空绘控组_实验报告.docx"
SUBMISSION_DOCX = ROOT / "docs" / "submission" / "AirInk_隔空绘控组_提交文档.docx"

ABSTRACT = (
    "随着笔记本摄像头与 MediaPipe 等轻量视觉模型的普及，隔空手势正在成为一种无需额外硬件的桌面交互方式。"
    "然而现有“手势鼠标”项目普遍存在误触、疲劳、缺少反馈、无法绘画、参数固定与跨 DPI 适配差等问题。"
    "本文设计并实现了 AirInk 隔空绘控——一个基于 MediaPipe HandLandmarker 21 点关键点的 Windows 隔空鼠标与绘画交互系统。"
    "系统采用“采集—感知—校准—平滑—有限状态机—输入执行”的分层架构：用掌长归一化几何特征识别点指、捏合、V 字、双指与张开手掌；"
    "用滞回、连续帧确认、位移/时长阈值、冷却与手部丢失保护构成防误触状态机；用五点单应矩阵、One Euro 平滑与 Per-Monitor V2 DPI 感知完成坐标映射；"
    "通过 SendInput、RegisterHotKey、透明穿透 HUD 与自有画板实现系统输入与反馈。"
    "针对鼠标与绘画两种语义，系统复用捏合姿态但区分“点击/拖拽”与“落笔/抬笔/笔压”。"
    "项目实现了首次使用向导、校准对话框、八页中文主界面、托盘、Profile 自动切换、诊断与日志、JSONL/合成关键点回放，"
    "并在自动化测试中覆盖 54 个用例，生成了 PyInstaller onedir 可运行包。离线合成评测显示，在归一化噪声 σ=0.002 下姿态分类准确率为 100%，σ=0.006 下为 97.8%；"
    "单帧特征、映射、平滑与状态机耗时约 0.04 ms；五点校准中心点误差随噪声从 0 增至约 17 px（σ=0.005）。"
    "本文同时如实给出当前验证边界：真实摄像头 + 真人手部、外部绘画软件与可运行包在干净机器上的完整 GUI 验收未纳入本次提交，留作后续工作。"
)
KEYWORDS = "MediaPipe；手势交互；空中鼠标；有限状态机；防误触；Windows 输入注入；人机交互"


def set_run(run, size: float = 10.5, bold: bool = False, name: str = "Times New Roman", east: str = "宋体", color: RGBColor | None = None, italic: bool = False):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    return run


def set_style_font(style, size: float, bold: bool, name: str = "Times New Roman", east: str = "宋体", color: RGBColor | None = None):
    style.font.name = name
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    rpr.rFonts.set(qn("w:eastAsia"), east)


def shade(paragraph_or_cell, hex_color: str):
    element = paragraph_or_cell._element
    pr = element.get_or_add_pPr() if hasattr(element, "get_or_add_pPr") else element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    pr.append(shd)


def set_cell_shading(cell, hex_color: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def set_cell_margins(cell, top: int = 60, bottom: int = 60, left: int = 80, right: int = 80):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for name, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def set_repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_field(paragraph, instruction: str, placeholder: str = ""):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    if placeholder:
        text_run = paragraph.add_run(placeholder)
    run2 = paragraph.add_run()
    run2._r.append(fld_end)
    return paragraph


def add_hyperlink(paragraph, url: str, text: str):
    """在段落末尾追加一个可点击的外部超链接."""
    part = paragraph.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    r_fonts = OxmlElement("w:rFonts")
    r_fonts.set(qn("w:ascii"), "Arial")
    r_fonts.set(qn("w:hAnsi"), "Arial")
    r_fonts.set(qn("w:eastAsia"), "宋体")
    r_pr.append(r_fonts)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    r_pr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(underline)
    size = OxmlElement("w:sz")
    size.set(qn("w:val"), "22")
    r_pr.append(size)
    new_run.append(r_pr)
    text_node = OxmlElement("w:t")
    text_node.text = text
    new_run.append(text_node)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return paragraph


def add_inline(paragraph, text: str, size: float = 10.5, color: RGBColor | None = None):
    tokens = re.split(r"(\*\*.*?\*\*|`[^`]*`)", text)
    for token in tokens:
        if not token:
            continue
        if token.startswith("**") and token.endswith("**") and len(token) >= 4:
            run = paragraph.add_run(token[2:-2])
            set_run(run, size=size, bold=True, color=color)
        elif token.startswith("`") and token.endswith("`") and len(token) >= 2:
            run = paragraph.add_run(token[1:-1])
            set_run(run, size=max(8.0, size - 1.0), name="Consolas", east="微软雅黑", color=color)
        else:
            run = paragraph.add_run(token)
            set_run(run, size=size, color=color)
    return paragraph


def setup_document() -> Document:
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.3)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.4)
    section.header_distance = Cm(1.2)
    section.footer_distance = Cm(1.2)

    styles = doc.styles
    normal = styles["Normal"]
    set_style_font(normal, 10.5, False)
    normal.paragraph_format.line_spacing = 1.45
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.first_line_indent = Pt(21)

    for name, size in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)):
        style = styles[name]
        set_style_font(style, size, True, name="Arial", east="黑体", color=RGBColor(0x1F, 0x3A, 0x5A))
        style.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.first_line_indent = Pt(0)
        style.paragraph_format.line_spacing = 1.2

    caption = styles.add_style("AirInkCaption", WD_STYLE_TYPE.PARAGRAPH)
    set_style_font(caption, 9, False, name="Arial", east="宋体", color=RGBColor(0x55, 0x66, 0x77))
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_before = Pt(2)
    caption.paragraph_format.space_after = Pt(8)
    caption.paragraph_format.first_line_indent = Pt(0)

    bullet = styles["List Bullet"]
    set_style_font(bullet, 10.5, False)
    bullet.paragraph_format.first_line_indent = Pt(0)
    bullet.paragraph_format.left_indent = Cm(0.75)
    bullet.paragraph_format.line_spacing = 1.35

    # 页眉页脚（封面不显示）
    section.different_first_page_header_footer = True
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("AirInk 隔空绘控 · 实验报告")
    set_run(run, size=9, name="Arial", east="微软雅黑", color=RGBColor(0x77, 0x88, 0x99))
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run("第 ")
    set_run(run, size=9, name="Arial", east="宋体", color=RGBColor(0x66, 0x77, 0x88))
    add_field(footer, "PAGE", "1")
    run = footer.add_run(" 页 / 共 ")
    set_run(run, size=9, name="Arial", east="宋体", color=RGBColor(0x66, 0x77, 0x88))
    add_field(footer, "NUMPAGES", "1")
    run = footer.add_run(" 页")
    set_run(run, size=9, name="Arial", east="宋体", color=RGBColor(0x66, 0x77, 0x88))
    for p in section.first_page_header.paragraphs:
        p.text = ""
    for p in section.first_page_footer.paragraphs:
        p.text = ""
    return doc


def add_cover(doc: Document) -> None:
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(p.add_run("Python 课程设计"), size=18, bold=True, name="Arial", east="黑体", color=RGBColor(0x2B, 0x5A, 0x7A))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(24)
    set_run(p.add_run("AirInk 隔空绘控"), size=34, bold=True, name="Arial", east="黑体", color=RGBColor(0x0F, 0x2A, 0x3F))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(10)
    set_run(p.add_run("——基于 MediaPipe 的 Windows 隔空鼠标与绘画交互系统"), size=15, bold=False, name="Arial", east="黑体", color=RGBColor(0x33, 0x4C, 0x66))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(18)
    set_run(p.add_run("项目类型：应用型　　｜　　组名：隔空绘控组"), size=12, name="Arial", east="宋体", color=RGBColor(0x44, 0x55, 0x66))
    for _ in range(3):
        doc.add_paragraph()
    info = [
        ("项目名称", "AirInk 隔空绘控"),
        ("组名 / 标题", "AirInk_隔空绘控组"),
        ("成员", "王海兵（2513204）、赵增豪（2512349）、陈绘羽（2510543）、郭宇情（2512401）"),
        ("课程 / 类型", "Python 课程设计 · 应用型"),
        ("提交日期", "2027 年 1 月"),
    ]
    table = doc.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for label, value in info:
        row = table.add_row()
        row.cells[0].width = Cm(3.6)
        row.cells[1].width = Cm(11.2)
        p0 = row.cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p0.paragraph_format.first_line_indent = Pt(0)
        set_run(p0.add_run(label + "："), size=10.5, bold=True, name="Arial", east="宋体", color=RGBColor(0x22, 0x33, 0x44))
        p1 = row.cells[1].paragraphs[0]
        p1.paragraph_format.first_line_indent = Pt(0)
        set_run(p1.add_run(value), size=10.5, name="Arial", east="宋体", color=RGBColor(0x22, 0x33, 0x44))
        set_cell_margins(row.cells[0])
        set_cell_margins(row.cells[1])
    # remove table borders by setting table style None
    table.style = "Table Grid"

    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(
        p.add_run("说明：界面截图由项目程序在离屏环境渲染，预览中的手部关键点为合成演示数据；真实手部与目标软件场景测试未纳入本次提交（见 6.5 节）。"),
        size=9,
        name="Arial",
        east="宋体",
        color=RGBColor(0x66, 0x77, 0x88),
    )
    doc.add_page_break()


def add_abstract(doc: Document) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(p.add_run("摘　要"), size=18, bold=True, name="Arial", east="黑体", color=RGBColor(0x1F, 0x3A, 0x5A))
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.line_spacing = 1.55
    add_inline(p, ABSTRACT, size=10.5)
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(8)
    set_run(p.add_run("关键词："), size=10.5, bold=True, name="Arial", east="黑体")
    set_run(p.add_run(KEYWORDS), size=10.5, name="Times New Roman", east="宋体")
    doc.add_page_break()


def parse_headings(md: str) -> list[tuple[int, str]]:
    result = []
    for line in md.splitlines():
        m = re.match(r"^(#{1,3})\s+(.*)$", line.strip())
        if m:
            result.append((len(m.group(1)), m.group(2).strip()))
    return result


def add_toc(doc: Document, headings: list[tuple[int, str]]) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(p.add_run("目　录"), size=18, bold=True, name="Arial", east="黑体", color=RGBColor(0x1F, 0x3A, 0x5A))
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_after = Pt(8)
    set_run(p.add_run("（便于阅读的静态目录；最终页码以 Word/PDF 排版为准。）"), size=9, name="Arial", east="宋体", color=RGBColor(0x77, 0x88, 0x99))
    for level, title in headings:
        if level > 2:
            continue
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.left_indent = Cm(0 if level == 1 else 0.8)
        p.paragraph_format.space_after = Pt(2 if level == 1 else 0)
        p.paragraph_format.space_before = Pt(5 if level == 1 else 0)
        set_run(
            p.add_run(title),
            size=11 if level == 1 else 10,
            bold=(level == 1),
            name="Arial",
            east="黑体" if level == 1 else "宋体",
            color=RGBColor(0x1F, 0x3A, 0x5A) if level == 1 else RGBColor(0x33, 0x44, 0x55),
        )
    doc.add_page_break()


def add_table(doc: Document, rows: list[list[str]]) -> None:
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        tr = table.rows[i]
        if i == 0:
            set_repeat_header(tr)
        for j in range(ncols):
            text = row[j] if j < len(row) else ""
            cell = tr.cells[j]
            set_cell_margins(cell)
            if i == 0:
                set_cell_shading(cell, "DCE6F1")
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(0)
            add_inline(p, text, size=9)
            if i == 0:
                for run in p.runs:
                    run.bold = True
    if len(rows) > 1:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)


def add_code_block(doc: Document, lines: list[str]) -> None:
    for line in lines:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.left_indent = Cm(0.25)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        shade(p, "F2F5F8")
        set_run(p.add_run(line if line else " "), size=8.5, name="Consolas", east="微软雅黑", color=RGBColor(0x22, 0x33, 0x44))
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)


def add_image(doc: Document, alt: str, path: Path) -> None:
    if not path.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_inline(p, f"[图片缺失: {path.name}]", size=9)
        return
    name = path.name.lower()
    if "architecture" in name:
        width = Cm(16.0)
    elif "calibration" in name:
        width = Cm(12.0)
    elif "hud" in name:
        width = Cm(15.0)
    else:
        width = Cm(15.0)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    run = p.add_run()
    run.add_picture(str(path), width=width)
    cap = doc.add_paragraph(alt, style="AirInkCaption")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER


def is_table_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?[\s:|-]+\|[\s:|-]*\s*", line)) and "-" in line


def add_markdown_body(doc: Document, md_path: Path, md_text: str) -> None:
    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        if not line.strip():
            i += 1
            continue
        # 代码块
        if line.strip().startswith("```"):
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i].rstrip("\n"))
                i += 1
            i += 1
            add_code_block(doc, code_lines)
            continue
        # 图片
        m = re.match(r"^\s*!\[(.*?)\]\((.*?)\)\s*$", line)
        if m:
            alt, rel = m.group(1), m.group(2)
            add_image(doc, alt, (md_path.parent / rel).resolve())
            i += 1
            continue
        # 标题
        m = re.match(r"^(#{1,3})\s+(.*)$", line.strip())
        if m:
            level = len(m.group(1))
            style = f"Heading {min(level, 3)}"
            p = doc.add_paragraph(style=style)
            add_inline(p, m.group(2).strip(), size={1: 16, 2: 13, 3: 11.5}[level], color=RGBColor(0x1F, 0x3A, 0x5A))
            for run in p.runs:
                run.bold = True
                set_run(run, size={1: 16, 2: 13, 3: 11.5}[level], bold=True, name="Arial", east="黑体", color=RGBColor(0x1F, 0x3A, 0x5A))
            i += 1
            continue
        # 表格
        if line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                row_line = lines[i].strip()
                if not is_table_separator(row_line):
                    cells = [c.strip() for c in row_line.strip("|").split("|")]
                    rows.append(cells)
                i += 1
            add_table(doc, rows)
            continue
        # 列表
        if line.lstrip().startswith("- "):
            text = line.lstrip()[2:]
            p = doc.add_paragraph(style="List Bullet")
            add_inline(p, text)
            i += 1
            continue
        # 引用
        if line.lstrip().startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Cm(0.6)
            add_inline(p, line.lstrip()[2:], size=9.5, color=RGBColor(0x55, 0x66, 0x77))
            i += 1
            continue
        # 普通段落：合并同段连续行
        parts = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|!\[|\||```|-\s|>\s)", lines[i].strip()):
            parts.append(lines[i].strip())
            i += 1
        p = doc.add_paragraph()
        add_inline(p, "".join(parts))


def build_report() -> None:
    md = REPORT_MD.read_text(encoding="utf-8")
    doc = setup_document()
    doc.core_properties.title = "AirInk 隔空绘控 实验报告"
    doc.core_properties.subject = "Python 课程设计"
    doc.core_properties.author = "AirInk Team"
    add_cover(doc)
    add_abstract(doc)
    add_toc(doc, parse_headings(md))
    add_markdown_body(doc, REPORT_MD, md)
    REPORT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(REPORT_DOCX)
    print("saved", REPORT_DOCX)


def build_submission() -> None:
    """按官方 Submission document - Project name 模板结构生成的提交文档."""
    doc = setup_document()
    doc.core_properties.title = "Submission document - AirInk_隔空绘控组"
    doc.core_properties.author = "AirInk Team"
    section = doc.sections[0]
    section.different_first_page_header_footer = False
    section.header.paragraphs[0].text = ""

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(
        p.add_run("Submission document - AirInk_隔空绘控组"),
        size=23,
        bold=True,
        name="Arial",
        east="黑体",
        color=RGBColor(0x0F, 0x2A, 0x3F),
    )
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    set_run(
        p.add_run("项目：AirInk 隔空绘控　｜　组名：隔空绘控组　｜　课程：Python 课程设计（应用型）"),
        size=10.5,
        name="Arial",
        east="宋体",
        color=RGBColor(0x55, 0x66, 0x77),
    )

    def h(text: str) -> None:
        q = doc.add_paragraph(style="Heading 1")
        add_inline(q, text, size=15, color=RGBColor(0x1F, 0x3A, 0x5A))
        for run in q.runs:
            set_run(run, size=15, bold=True, name="Arial", east="黑体", color=RGBColor(0x1F, 0x3A, 0x5A))

    def para(text: str) -> None:
        q = doc.add_paragraph()
        add_inline(q, text)

    def bullet(text: str) -> None:
        q = doc.add_paragraph(style="List Bullet")
        add_inline(q, text)

    # 1. Introduction
    h("1. 🙌 Introduction of the project")
    para(
        "AirInk 隔空绘控是一个基于 MediaPipe HandLandmarker 的 Windows 隔空鼠标与绘画交互系统。它使用普通摄像头捕捉手部 21 个关键点，"
        "把食指点指、拇指-食指捏合、V 字、双指并拢与张开手掌映射为鼠标移动、单击/双击、拖拽、右键、滚动，以及绘画模式下的落笔、抬笔与笔压。"
    )
    para(
        "项目的定位不是又一个手势识别 Demo，而是给 Windows 增加一层可校准、防误触、可暂停、能写能画的空中输入层。"
        "系统包含：启动默认暂停、张开手掌暂停、手部丢失自动抬键并冻结光标、全局热键急停（Ctrl+Alt+Q）、本应用窗口聚焦时暂停系统注入；"
        "透明穿透 HUD 显示手势状态、确认进度与笔压；五点透视校准与 Per-Monitor V2 DPI 感知；One Euro 平滑；YAML 配置与按前景应用切换的 Profile；"
        "以及支持笔压、撤销/重做与 PNG 导出的自有画板。"
    )
    para(
        "实现采用 Python 3.10–3.12、MediaPipe HandLandmarker（本地模型）、OpenCV、PySide6/Qt6 与 ctypes；"
        "鼠标/键盘注入基于 Windows SendInput，全局热键基于 RegisterHotKey；核心状态机与映射不依赖界面或 Win32，可回放合成关键点做单元测试。"
        "项目提供 54 个 pytest 用例、离线合成评测脚本，以及一份 3 分 55 秒的演示视频。"
    )

    # 2. Source Code
    h("2. 📂 Source Code")
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(p.add_run("Github link："), size=11, bold=True, name="Arial", east="黑体", color=RGBColor(0x22, 0x33, 0x44))
    add_hyperlink(p, "https://github.com/Helios1919/AirInk", "https://github.com/Helios1919/AirInk")
    set_run(
        p.add_run("（源码同时随提交包以 AirInk_隔空绘控组_源码.zip 提供）"),
        size=10,
        name="Arial",
        east="宋体",
        color=RGBColor(0x55, 0x66, 0x77),
    )
    para(
        "源码说明：入口为 main.py；代码位于 airink/（视觉/状态机、校准、平滑、输入注入、界面、HUD、画板等），"
        "同时包含 configs/、models/hand_landmarker.task、tests/、scripts/ 与 docs/。"
        "运行环境与安装方式见 README.md 与 requirements.txt；首次运行先执行 python scripts\\download_model.py。"
    )
    para(
        "自有 Python 代码约 9,600 行（含界面、测试与脚本，不含第三方库与模型）；关键模块与职责见实验报告第 3.4 节。"
    )

    # 3. Lab Report
    h("3. 📑 Lab Report（这部分需要单独提交）")
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    set_run(
        p.add_run("AirInk_隔空绘控组_实验报告.docx"),
        size=11.5,
        bold=True,
        name="Arial",
        east="宋体",
        color=RGBColor(0x22, 0x33, 0x44),
    )
    para(
        "实验报告作为单独文件提交，本提交文档不重复粘贴其正文。报告按应用型课程设计要求覆盖项目功能、实现思路、技术栈、环境、交互设计、"
        "测试与评测、部署文档、团队分工、参考文献与诚实验证边界。"
    )
    doc.add_page_break()

    # 4. Member division
    h("4. 😺 Member division of labor")
    para("All members participated fully in creating this project. 具体分工如下：")
    add_table(
        doc,
        [
            ["成员（姓名 + 学号）", "主要职责", "主要交付"],
            ["王海兵（2513204）", "视觉与算法：MediaPipe、特征、状态机、One Euro、回放测试夹具", "tests/test_features.py、test_fsm.py、test_smoother.py"],
            ["赵增豪（2512349）", "Windows 系统：SendInput、RegisterHotKey、DPI/多屏、Profile、打包", "actions/、system/、scripts/build_windows.ps1"],
            ["陈绘羽（2510543）", "界面与交互：主窗口八页、HUD、校准向导、画板、托盘、首次向导", "ui/"],
            ["郭宇情（2512401）", "测试与交付：测试计划、指标脚本、文档、视频、提交材料", "docs/、评测脚本、tests/test_runtime_pipeline.py"],
        ],
    )
    para("每位成员都有代码、测试或文档产出；分工按项目方案与提交记录整理。")

    # 5. Others
    h("5. Others")
    para("演示视频：AirInk_隔空绘控组_演示视频.mp4（3 分 55 秒，1920×1080，中文旁白；手部数据使用合成关键点回放，并在画面与片尾中标注）。")
    para(
        "验证记录：54 个 pytest 用例在 Linux/WSL 与 Windows 离屏环境均通过；离线合成评测结果见 docs/evaluation/（姿态分类、事件序列与校准误差）；"
        "HandLandmarker 模型加载与空白/噪声帧推理冒烟通过；PyInstaller 6.22.3 onedir 可运行包已生成并离屏启动冒烟通过。"
    )
    para(
        "真实场景测试：按团队决定，本次提交不做真实摄像头、真人手部与外部绘画软件（Paint/Krita）场景测试；"
        "演示视频、截图与评测数据以合成关键点回放为主，实验报告 6.5 节已如实说明这一验证边界。相关流程保留作为后续工作。"
    )
    para(
        "原创性与 AI 辅助：项目代码、界面、HUD、画板、状态机、校准/平滑与测试为自研，未复制开源项目代码；"
        "实现与文档整理使用 AI 编程助手作为辅助工具，需求确认、运行验证、测试与最终提交由项目组负责。"
        "第三方依赖、模型与论文引用见 THIRD_PARTY_NOTICES.md 与实验报告参考文献。"
    )
    para(
        "运行方式：在源码目录执行 python main.py；无摄像头时可使用 configs\\demo_mouse.yaml、demo_draw.yaml 或 demo_calibration.yaml；"
        "详见 README.md。提交材料包括本提交文档、实验报告（单独提交）与演示视频；GitHub 仓库：https://github.com/Helios1919/AirInk。"
    )
    SUBMISSION_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(SUBMISSION_DOCX)
    print("saved", SUBMISSION_DOCX)


if __name__ == "__main__":
    build_report()
    build_submission()
