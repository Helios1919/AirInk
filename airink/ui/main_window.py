"""AirInk 主窗口：侧边导航 + 概览/校准/手势/模式/输入/画板/诊断/关于."""

from __future__ import annotations

import copy
import dataclasses
import time
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import (
    AppConfig,
    ConfigError,
    ProfileConfig,
    resource_path,
    reset_to_defaults,
    save_config,
    user_data_dir,
)
from ..core.events import EventKind
from ..runtime import BLOCKED, CANVAS, EXTERNAL
from ..system.hotkeys import parse_hotkey
from ..system.screen import virtual_screen
from ..vision.tracker import resolve_model_path
from .calibration_dialog import CalibrationDialog
from .canvas import CanvasPage
from .theme import ACCENT, ACCENT_WARM, DANGER, MUTED, SUCCESS, WARNING
from .ui_coords import logical_rect_for_physical
from .widgets import (
    CalibrationDiagram,
    Chip,
    GestureTable,
    LogList,
    Pill,
    PreviewWidget,
    StatCard,
    card,
    card_title,
)
from .wizard import WizardDialog

PAGE_TITLES = [
    ("概览", "状态、实时预览、启用与暂停"),
    ("校准", "五点透视校准，把指尖对准屏幕"),
    ("手势与阈值", "调节捏合、拖动、右键、滚动与笔压参数"),
    ("模式与 Profile", "鼠标 / 绘画模式，按前景应用自动切换"),
    ("摄像头与输入", "输入源、坐标平滑、界面、安全与全局热键"),
    ("画板", "自有画板：笔压、撤销/重做、导出 PNG"),
    ("诊断", "性能指标、事件日志与输入注入状态"),
    ("关于", "项目说明、隐私与致谢"),
]

NAV_ITEMS = [
    ("◉", "概览"),
    ("◎", "校准"),
    ("≡", "手势与阈值"),
    ("⇄", "模式与 Profile"),
    ("▣", "摄像头与输入"),
    ("✎", "画板"),
    ("◔", "诊断"),
    ("ⓘ", "关于"),
]


def _spin(lo: int, hi: int, value: int, step: int = 1, suffix: str = "") -> QSpinBox:
    box = QSpinBox()
    box.setRange(lo, hi)
    box.setSingleStep(step)
    box.setValue(value)
    if suffix:
        box.setSuffix(suffix)
    return box


def _dspin(lo: float, hi: float, value: float, step: float = 0.01, decimals: int = 2, suffix: str = "") -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(lo, hi)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    box.setValue(value)
    if suffix:
        box.setSuffix(suffix)
    return box


class MainWindow(QMainWindow):
    config_saved = Signal()
    hidden_to_tray = Signal()

    def __init__(self, runtime, config_path=None, parent=None):
        super().__init__(parent)
        self.runtime = runtime
        self.config_path = config_path
        self._packet = None
        self._last_ui_update = 0.0
        self._syncing = False
        self._tray_enabled = False
        self._force_quit = False
        self._preview_empty = True
        self._last_error = ""
        self._last_error_time = 0.0
        self._current_page = 0
        self._gesture_spins: dict[str, object] = {}
        self._input_controls: dict[str, object] = {}
        self._diag_labels: dict[str, QLabel] = {}
        self._counter_labels: dict[str, QLabel] = {}
        self.setWindowTitle("AirInk 隔空绘控")
        self.setMinimumSize(1120, 720)
        self.resize(1340, 860)
        icon_path = resource_path("assets", "icon.png")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self._build_ui()
        self._connect_runtime()
        self._refresh_all_controls()
        self._go(0)

    # ================================================================== 构建界面
    def cfg(self) -> AppConfig:
        return self.runtime.cfg

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("AppRoot")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_sidebar())

        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(22, 16, 22, 14)
        main_layout.setSpacing(12)
        main_layout.addLayout(self._build_header())
        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack, 1)
        outer.addWidget(main, 1)

        self.stack.addWidget(self._wrap(self._build_overview()))
        self.stack.addWidget(self._wrap(self._build_calibration()))
        self.stack.addWidget(self._wrap(self._build_gestures()))
        self.stack.addWidget(self._wrap(self._build_modes()))
        self.stack.addWidget(self._wrap(self._build_input()))
        self.canvas_page = CanvasPage(self.runtime, self)
        self.canvas_page.air_mode_changed.connect(self._on_canvas_air_changed)
        self.stack.addWidget(self.canvas_page)
        self.stack.addWidget(self._wrap(self._build_diagnostics()))
        self.stack.addWidget(self._wrap(self._build_about()))
        self.statusBar().showMessage("就绪 · 输入默认处于暂停状态，点击“启用输入”后开始")

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(214)
        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(14, 18, 14, 14)
        lay.setSpacing(6)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        icon_label = QLabel()
        icon_path = resource_path("assets", "icon.png")
        if icon_path.exists():
            icon_label.setPixmap(QPixmap(str(icon_path)).scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand_row.addWidget(icon_label)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand = QLabel("AirInk")
        brand.setObjectName("Brand")
        sub = QLabel("隔空绘控 · v1.0")
        sub.setObjectName("BrandSub")
        brand_text.addWidget(brand)
        brand_text.addWidget(sub)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        lay.addLayout(brand_row)
        lay.addSpacing(12)
        section = QLabel("工作台")
        section.setObjectName("NavSection")
        lay.addWidget(section)
        self.nav_buttons: list[QPushButton] = []
        for index, (icon, text) in enumerate(NAV_ITEMS):
            btn = QPushButton(f"{icon}   {text}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, i=index: self._go(i))
            lay.addWidget(btn)
            self.nav_buttons.append(btn)
        lay.addStretch(1)
        privacy = Pill("● 本地处理 · 不上传", "ok")
        lay.addWidget(privacy)
        tip = QLabel("张手暂停 · Ctrl+Alt+Q 急停\nv1.0.0 · 课程设计")
        tip.setObjectName("CardHint")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        return sidebar

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(10)
        left = QVBoxLayout()
        left.setSpacing(1)
        self.page_title = QLabel("概览")
        self.page_title.setObjectName("PageTitle")
        self.page_subtitle = QLabel("")
        self.page_subtitle.setObjectName("PageSubtitle")
        left.addWidget(self.page_title)
        left.addWidget(self.page_subtitle)
        header.addLayout(left)
        header.addStretch(1)
        self.track_pill = Pill("等待中", "muted")
        self.gesture_pill = Pill("手势 —", "muted")
        self.fps_pill = Pill("0 FPS", "muted")
        self.mode_pill = Pill("鼠标模式", "info")
        for widget in (self.track_pill, self.gesture_pill, self.fps_pill, self.mode_pill):
            header.addWidget(widget)
        self.enable_btn = QPushButton("启用输入")
        self.enable_btn.setObjectName("PrimaryButton")
        self.enable_btn.setCursor(Qt.PointingHandCursor)
        self.enable_btn.setMinimumWidth(112)
        self.enable_btn.clicked.connect(self.toggle_input)
        header.addWidget(self.enable_btn)
        return header

    @staticmethod
    def _wrap(widget: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setWidget(widget)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        return area

    # ================================================================== 概览页
    def _build_overview(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        stats = QHBoxLayout()
        stats.setSpacing(14)
        self.stat_mode = StatCard("当前模式", "鼠标模式", "Ctrl+Alt+1 / 2 切换", ACCENT)
        self.stat_track = StatCard("跟踪状态", "等待中", "—", MUTED)
        self.stat_gesture = StatCard("当前手势", "—", "—")
        self.stat_perf = StatCard("性能", "0 FPS", "推理 — ms · 延迟 — ms", SUCCESS)
        for s in (self.stat_mode, self.stat_track, self.stat_gesture, self.stat_perf):
            stats.addWidget(s, 1)
        lay.addLayout(stats)

        middle = QHBoxLayout()
        middle.setSpacing(14)
        preview_card, preview_layout = card()
        title_row = QHBoxLayout()
        title_row.addWidget(card_title("实时画面", "摄像头画面仅在本机内存中处理；合成演示使用合成关键点。"))
        title_row.addStretch(1)
        self.preview_pill = Pill("等待输入源", "muted")
        title_row.addWidget(self.preview_pill)
        preview_layout.addLayout(title_row)
        self.preview = PreviewWidget(placeholder="等待输入源…")
        preview_layout.addWidget(self.preview, 1)
        footer = QHBoxLayout()
        self.ov_enable_btn = QPushButton("启用输入")
        self.ov_enable_btn.setObjectName("PrimaryButton")
        self.ov_enable_btn.clicked.connect(self.toggle_input)
        recal = QPushButton("重新校准")
        recal.clicked.connect(self.open_calibration_dialog)
        open_canvas = QPushButton("打开画板")
        open_canvas.clicked.connect(lambda: self._go(5))
        footer.addWidget(self.ov_enable_btn)
        footer.addWidget(recal)
        footer.addWidget(open_canvas)
        footer.addStretch(1)
        preview_layout.addLayout(footer)
        middle.addWidget(preview_card, 3)

        right = QVBoxLayout()
        right.setSpacing(14)
        quick_card, quick_layout = card()
        quick_layout.addWidget(card_title("开始使用", "首次使用建议按顺序完成向导；之后只需先校准一次。"))
        for text in (
            "1. 在“摄像头与输入”确认输入源并保存；",
            "2. 打开“校准”，把食指指尖依次对准五个目标；",
            "3. 回到概览点击“启用输入”，将手移到摄像头前；",
            "4. 张手暂停，按 Ctrl+Alt+P 恢复，Ctrl+Alt+Q 急停。",
        ):
            label = QLabel(text)
            label.setObjectName("BodyText")
            label.setWordWrap(True)
            quick_layout.addWidget(label)
        chips = QHBoxLayout()
        for text in ("Ctrl+Alt+1 鼠标", "Ctrl+Alt+2 绘画", "Ctrl+Alt+P 暂停", "Ctrl+Alt+Q 急停"):
            chips.addWidget(Chip(text))
        quick_layout.addLayout(chips)
        right.addWidget(quick_card)
        status_card, status_layout = card()
        status_layout.addWidget(card_title("当前状态"))
        self.ov_injection = self._kv_row(status_layout, "输入注入")
        self.ov_mode = self._kv_row(status_layout, "模式")
        self.ov_calib = self._kv_row(status_layout, "校准")
        self.ov_ui_mode = self._kv_row(status_layout, "前台状态")
        note = QLabel("本应用窗口在前台时不会向系统注入输入；自有画板页面直接把事件送入画板。")
        note.setObjectName("CardHint")
        note.setWordWrap(True)
        status_layout.addWidget(note)
        right.addWidget(status_card)
        right.addStretch(1)
        right_widget = QWidget()
        right_widget.setLayout(right)
        middle.addWidget(right_widget, 2)
        lay.addLayout(middle, 1)

        log_card, log_layout = card(margins=(16, 12, 16, 12))
        log_head = QHBoxLayout()
        log_head.addWidget(card_title("最近事件"))
        log_head.addStretch(1)
        clear_log = QPushButton("清空")
        clear_log.setObjectName("GhostButton")
        clear_log.clicked.connect(lambda: self.log_list.clear())
        log_head.addWidget(clear_log)
        log_layout.addLayout(log_head)
        self.log_list = LogList(max_items=150)
        self.log_list.setMinimumHeight(120)
        self.log_list.setMaximumHeight(170)
        log_layout.addWidget(self.log_list)
        lay.addWidget(log_card)
        return page

    @staticmethod
    def _kv_row(parent_layout, key: str, value: str = "—") -> QLabel:
        row = QHBoxLayout()
        k = QLabel(key)
        k.setObjectName("CardHint")
        k.setFixedWidth(74)
        v = QLabel(value)
        v.setObjectName("BodyText")
        v.setWordWrap(True)
        row.addWidget(k)
        row.addWidget(v, 1)
        parent_layout.addLayout(row)
        return v

    # ================================================================== 校准页
    def _build_calibration(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(14)
        left_card, left_layout = card()
        left_layout.addWidget(card_title("当前校准状态", "四个角点拟合透视变换，中心点用于校验。"))
        self.cal_big = QLabel("尚未校准")
        self.cal_big.setStyleSheet("font-size: 24px; font-weight: 800; color: #fb923c;")
        left_layout.addWidget(self.cal_big)
        self.cal_detail = QLabel("未校准时使用默认映射（画面中央 80% 区域映射全屏）。")
        self.cal_detail.setObjectName("BodyText")
        self.cal_detail.setWordWrap(True)
        left_layout.addWidget(self.cal_detail)
        self.cal_monitor = QLabel("")
        self.cal_monitor.setObjectName("CardHint")
        left_layout.addWidget(self.cal_monitor)
        buttons = QHBoxLayout()
        start = QPushButton("开始五点校准")
        start.setObjectName("PrimaryButton")
        start.clicked.connect(self.open_calibration_dialog)
        clear = QPushButton("清除校准")
        clear.setObjectName("DangerButton")
        clear.clicked.connect(self._clear_calibration)
        buttons.addWidget(start)
        buttons.addWidget(clear)
        buttons.addStretch(1)
        left_layout.addLayout(buttons)
        left_layout.addStretch(1)
        row.addWidget(left_card, 3)
        right_card, right_layout = card()
        right_layout.addWidget(card_title("映射示意", "1 左上 · 2 右上 · 3 右下 · 4 左下 · 5 中心校验"))
        self.cal_diagram = CalibrationDiagram()
        right_layout.addWidget(self.cal_diagram, 1)
        row.addWidget(right_card, 2)
        lay.addLayout(row, 1)

        steps_card, steps_layout = card()
        steps_layout.addWidget(card_title("校准步骤"))
        for text in (
            "① 保持手距摄像头 40~70cm，食指点指，让手掌完整出现在画面中；",
            "② 打开校准后，把系统识别的蓝色圆点移到高亮目标圆环内，保持约 0.5 秒；",
            "③ 依次完成左上、右上、右下、左下四个角点，最后完成中心点校验；",
            "④ 中心误差过大时检查光照、手部遮挡或重新站得更远，再试一次。",
        ):
            label = QLabel(text)
            label.setObjectName("BodyText")
            label.setWordWrap(True)
            steps_layout.addWidget(label)
        note = QLabel(
            "坐标一律以物理像素计算，程序启动时声明 Per-Monitor V2 DPI 感知；"
            "切换目标显示器会清除现有校准，需要重新校准。"
        )
        note.setObjectName("CardHint")
        note.setWordWrap(True)
        steps_layout.addWidget(note)
        lay.addWidget(steps_card)
        return page

    # ================================================================== 手势页
    def _build_gestures(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(14)
        form_card, form_layout = card()
        form_layout.addWidget(card_title("手势参数", "修改会立即作用于状态机；点击“保存参数”写入配置文件。"))
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(7)
        specs = [
            ("pinch_enter", "捏合进入阈值（距/掌长）", 0.05, 0.80, 0.01, 2),
            ("pinch_exit", "捏合退出阈值（滞回）", 0.10, 0.90, 0.01, 2),
            ("pinch_min_index_angle", "捏合时食指最小夹角", 40.0, 180.0, 1.0, 1),
            ("extend_angle", "手指伸直判定角度", 120.0, 180.0, 1.0, 1),
            ("extend_tip_ratio", "指尖距离兜底比", 1.0, 1.6, 0.01, 2),
            ("click_max_ms", "单击最长持续时间", 50.0, 800.0, 10.0, 0),
            ("click_max_px", "单击最大位移", 0.0, 50.0, 1.0, 0),
            ("drag_hold_ms", "捏合保持 → 拖拽", 100.0, 1500.0, 10.0, 0),
            ("double_click_ms", "双击判定间隔", 120.0, 1000.0, 10.0, 0),
            ("right_click_hold_ms", "V 字右键确认时长", 100.0, 1500.0, 10.0, 0),
            ("scroll_enter_ms", "滚动姿态稳定时间", 50.0, 1000.0, 10.0, 0),
            ("scroll_gain", "滚动增益（轮齿/画面高）", 100.0, 5000.0, 50.0, 0),
            ("confirm_frames", "姿态连续确认帧数", 1, 10, 1, 0),
            ("cooldown_ms", "动作冷却时间", 0.0, 1000.0, 10.0, 0),
            ("lost_hand_ms", "手部丢失释放阈值", 50.0, 1000.0, 10.0, 0),
            ("palm_pause_ms", "张开手掌暂停确认", 50.0, 1000.0, 10.0, 0),
            ("anchor_wait_ms", "落笔锚点等待", 0.0, 300.0, 5.0, 0),
            ("anchor_max_px", "落笔锚点稳定阈值", 0.0, 40.0, 1.0, 0),
            ("pressure_min", "最小笔压", 0.05, 1.0, 0.05, 2),
            ("pressure_max", "最大笔压", 0.05, 1.0, 0.05, 2),
            ("v_min_spread", "V 字最小张角距离", 0.15, 0.80, 0.01, 2),
            ("two_finger_max_spread", "双指并拢最大距离", 0.05, 0.40, 0.01, 2),
        ]
        for name, label, lo, hi, step, decimals in specs:
            if decimals == 0:
                spin = _spin(int(lo), int(hi), int(getattr(self.cfg().gestures, name)), int(step))
            else:
                spin = _dspin(lo, hi, float(getattr(self.cfg().gestures, name)), step, decimals)
            self._gesture_spins[name] = spin
            form.addRow(label, spin)
        form_layout.addLayout(form)
        btns = QHBoxLayout()
        save = QPushButton("保存参数")
        save.setObjectName("PrimaryButton")
        save.clicked.connect(self._save_gestures)
        reset = QPushButton("恢复默认")
        reset.clicked.connect(self._reset_gestures)
        btns.addWidget(save)
        btns.addWidget(reset)
        btns.addStretch(1)
        form_layout.addLayout(btns)
        self.gesture_status = QLabel("")
        self.gesture_status.setObjectName("CardHint")
        form_layout.addWidget(self.gesture_status)
        row.addWidget(form_card, 3)
        cheat_card, cheat_layout = card()
        cheat_layout.addWidget(card_title("手势速查卡", "鼠标 / 绘画模式共用姿态，动作语义随模式切换。"))
        self.gesture_table = GestureTable("mouse")
        cheat_layout.addWidget(self.gesture_table)
        hint = QLabel(
            "捏合进入/退出采用不同阈值（滞回），姿态需连续 2 帧确认；"
            "每个动作有 150ms 冷却。V 字与双指滚动期间 HUD 会显示进度。"
        )
        hint.setObjectName("CardHint")
        hint.setWordWrap(True)
        cheat_layout.addWidget(hint)
        cheat_layout.addStretch(1)
        row.addWidget(cheat_card, 2)
        lay.addLayout(row)
        return page

    # ================================================================== 模式页
    def _build_modes(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        mode_card, mode_layout = card()
        mode_layout.addWidget(card_title("工作模式", "同一套手势引擎，两种输入语义。"))
        radios = QHBoxLayout()
        radios.setSpacing(14)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        for mode, title, desc, color in (
            ("mouse", "鼠标模式", "移动光标、左键单击/双击、拖拽、右键、滚轮；适合桌面与演示。", ACCENT),
            ("draw", "绘画模式", "食指尖为笔尖，捏合落笔、松开抬笔，笔压映射到自有画板。", ACCENT_WARM),
        ):
            frame = QFrame()
            frame.setObjectName("InnerCard")
            box = QVBoxLayout(frame)
            box.setContentsMargins(14, 12, 14, 12)
            radio = QRadioButton(title)
            radio.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {color};")
            radio.toggled.connect(lambda checked, m=mode: self._on_mode_radio(m, checked))
            self.mode_group.addButton(radio)
            setattr(self, f"mode_{mode}_radio", radio)
            d = QLabel(desc)
            d.setObjectName("CardHint")
            d.setWordWrap(True)
            box.addWidget(radio)
            box.addWidget(d)
            radios.addWidget(frame, 1)
        mode_layout.addLayout(radios)
        self.auto_profile = QCheckBox("按前景应用自动切换模式（Profile）")
        self.auto_profile.toggled.connect(self._on_auto_profile_toggled)
        mode_layout.addWidget(self.auto_profile)
        hint = QLabel(
            "Profile 只在系统未处于本应用、且模式不同时切换；浏览器/PPT/Explorer 使用鼠标模式，"
            "Paint/Krita 使用绘画模式。自动切换也会被记录在事件日志中。"
        )
        hint.setObjectName("CardHint")
        hint.setWordWrap(True)
        mode_layout.addWidget(hint)
        lay.addWidget(mode_card)

        prof_card, prof_layout = card()
        head = QHBoxLayout()
        head.addWidget(card_title("应用 Profile", "按进程名（不区分大小写）匹配；进程名可用逗号分隔。"))
        head.addStretch(1)
        self.profile_status = QLabel("")
        self.profile_status.setObjectName("CardHint")
        head.addWidget(self.profile_status)
        prof_layout.addLayout(head)
        self.profile_table = QTableWidget(0, 5)
        self.profile_table.setHorizontalHeaderLabels(
            ["名称", "匹配进程（逗号分隔）", "模式 mouse/draw", "目标 system/external", "窗口标题关键字"]
        )
        self.profile_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.profile_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.profile_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.profile_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.profile_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.profile_table.verticalHeader().setVisible(False)
        self.profile_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.profile_table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed | QAbstractItemView.SelectedClicked
        )
        self.profile_table.setMinimumHeight(200)
        prof_layout.addWidget(self.profile_table)
        prof_btns = QHBoxLayout()
        add = QPushButton("添加 Profile")
        add.clicked.connect(self._add_profile_row)
        delete = QPushButton("删除选中")
        delete.setObjectName("DangerButton")
        delete.clicked.connect(self._delete_profile_rows)
        save_prof = QPushButton("保存 Profile")
        save_prof.setObjectName("PrimaryButton")
        save_prof.clicked.connect(self._save_profiles)
        prof_btns.addWidget(add)
        prof_btns.addWidget(delete)
        prof_btns.addStretch(1)
        prof_btns.addWidget(save_prof)
        prof_layout.addLayout(prof_btns)
        lay.addWidget(prof_card, 1)
        return page

    # ================================================================== 输入页
    def _build_input(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)

        # 输入源
        source_tab = QWidget()
        sl = QVBoxLayout(source_tab)
        sl.setContentsMargins(16, 14, 16, 14)
        sl.setSpacing(10)
        form = QFormLayout()
        self.source_combo = QComboBox()
        self.source_combo.addItem("摄像头（MediaPipe 实时）", "camera")
        self.source_combo.addItem("合成演示（无需摄像头）", "synthetic")
        self.source_combo.addItem("关键点回放（JSONL）", "replay")
        self.source_combo.currentIndexChanged.connect(self._update_source_fields)
        form.addRow("输入源", self.source_combo)
        sl.addLayout(form)
        self.camera_group = QGroupBox("摄像头")
        cg = QFormLayout(self.camera_group)
        self.cam_index = _spin(0, 9, 0)
        self.cam_width = _spin(320, 3840, 1280, 160)
        self.cam_height = _spin(240, 2160, 720, 120)
        self.cam_fps = _spin(10, 60, 30)
        self.cam_mirror = QCheckBox("镜像画面（手向右 → 光标向右）")
        self.cam_preview = QCheckBox("在主窗口显示摄像头预览")
        cg.addRow("设备编号", self.cam_index)
        self.cam_width.setSuffix(" px")
        self.cam_height.setSuffix(" px")
        self.cam_fps.setSuffix(" fps")
        cg.addRow("宽度", self.cam_width)
        cg.addRow("高度", self.cam_height)
        cg.addRow("采集帧率", self.cam_fps)
        cg.addRow("", self.cam_mirror)
        cg.addRow("", self.cam_preview)
        sl.addWidget(self.camera_group)
        self.synthetic_group = QGroupBox("合成演示")
        sg = QFormLayout(self.synthetic_group)
        self.scenario_combo = QComboBox()
        self.scenario_combo.addItem("鼠标模式演示", "mouse_demo")
        self.scenario_combo.addItem("绘画模式演示", "draw_demo")
        self.scenario_combo.addItem("校准演示", "calibration")
        sg.addRow("演示剧情", self.scenario_combo)
        note = QLabel("合成数据只用于演示与测试，不代表真实手部检测结果；HUD 与预览中会标注。")
        note.setObjectName("CardHint")
        note.setWordWrap(True)
        sg.addRow(note)
        sl.addWidget(self.synthetic_group)
        self.replay_group = QGroupBox("关键点回放")
        rg = QFormLayout(self.replay_group)
        self.replay_edit = QLineEdit()
        browse = QPushButton("浏览…")
        browse.clicked.connect(self._browse_replay)
        row = QHBoxLayout()
        row.addWidget(self.replay_edit, 1)
        row.addWidget(browse)
        rg.addRow("JSONL 文件", row)
        sl.addWidget(self.replay_group)
        mp = QLabel("模型：" + str(resolve_model_path(self.cfg().tracking.model_path)))
        mp.setObjectName("CardHint")
        mp.setWordWrap(True)
        sl.addWidget(mp)
        sl.addStretch(1)
        tabs.addTab(source_tab, "输入源")

        # 坐标与平滑
        map_tab = QWidget()
        ml = QVBoxLayout(map_tab)
        ml.setContentsMargins(16, 14, 16, 14)
        f2 = QFormLayout()
        self.monitor_combo = QComboBox()
        self.monitor_combo.addItem("主显示器", "primary")
        self.monitor_combo.addItem("全部显示器（虚拟桌面）", "all")
        self.monitor_combo.addItem("显示器 1", "index:1")
        self.monitor_combo.addItem("显示器 2", "index:2")
        self.comfort_spin = _dspin(0.30, 1.0, 0.80, 0.05, 2)
        self.smoothing_combo = QComboBox()
        self.smoothing_combo.addItem("One Euro（推荐）", "one_euro")
        self.smoothing_combo.addItem("EMA（轻量）", "ema")
        self.smoothing_combo.addItem("关闭", "off")
        self.oe_min = _dspin(0.1, 10.0, 1.0, 0.1, 2)
        self.oe_beta = _dspin(0.0, 1.0, 0.02, 0.01, 2)
        self.oe_d = _dspin(0.1, 10.0, 1.0, 0.1, 2)
        self.ema_alpha = _dspin(0.05, 0.95, 0.35, 0.05, 2)
        f2.addRow("目标屏幕", self.monitor_combo)
        f2.addRow("舒适区比例", self.comfort_spin)
        f2.addRow("平滑方式", self.smoothing_combo)
        f2.addRow("OneEuro min_cutoff", self.oe_min)
        f2.addRow("OneEuro beta", self.oe_beta)
        f2.addRow("OneEuro d_cutoff", self.oe_d)
        f2.addRow("EMA alpha", self.ema_alpha)
        ml.addLayout(f2)
        note = QLabel(
            "舒适区：只把摄像头中央该比例的区域映射到整个目标屏幕，比例越小手越不需要大幅移动。"
            "更改目标屏幕会清除旧校准。"
        )
        note.setObjectName("CardHint")
        note.setWordWrap(True)
        ml.addWidget(note)
        ml.addStretch(1)
        tabs.addTab(map_tab, "坐标与平滑")

        # 界面与安全
        ui_tab = QWidget()
        ul = QVBoxLayout(ui_tab)
        ul.setContentsMargins(16, 14, 16, 14)
        f3 = QFormLayout()
        self.hud_check = QCheckBox("显示悬浮 HUD")
        self.hud_opacity = _dspin(0.2, 1.0, 0.85, 0.05, 2)
        self.hud_scale = _dspin(0.6, 2.2, 1.0, 0.1, 1)
        self.skeleton_check = QCheckBox("在预览中显示手部骨架")
        self.pause_own_check = QCheckBox("本应用窗口在前台时暂停系统注入")
        self.start_paused_check = QCheckBox("启动时默认暂停")
        f3.addRow("", self.hud_check)
        f3.addRow("HUD 不透明度", self.hud_opacity)
        f3.addRow("HUD 缩放", self.hud_scale)
        f3.addRow("", self.skeleton_check)
        f3.addRow("", self.pause_own_check)
        f3.addRow("", self.start_paused_check)
        ul.addLayout(f3)
        note = QLabel(
            "安全约定：HUD 完全鼠标穿透且不抢焦点；急停后必须手动恢复；手部丢失超过阈值会自动抬起按键并冻结光标。"
        )
        note.setObjectName("CardHint")
        note.setWordWrap(True)
        ul.addWidget(note)
        ul.addStretch(1)
        tabs.addTab(ui_tab, "界面与安全")

        # 热键
        hot_tab = QWidget()
        hl = QVBoxLayout(hot_tab)
        hl.setContentsMargins(16, 14, 16, 14)
        f4 = QFormLayout()
        self.hotkey_edits: dict[str, QLineEdit] = {}
        for key, label in (
            ("pause", "暂停 / 恢复"),
            ("mouse", "切换鼠标模式"),
            ("draw", "切换绘画模式"),
            ("emergency", "急停"),
            ("undo", "画板撤销"),
        ):
            edit = QLineEdit(getattr(self.cfg().hotkeys, key))
            self.hotkey_edits[key] = edit
            f4.addRow(label, edit)
        hl.addLayout(f4)
        note = QLabel(
            "格式示例：Ctrl+Alt+P、Ctrl+Shift+F2。保存后立即重新注册全局热键；"
            "若组合键被占用，诊断页与托盘会给出提示。"
        )
        note.setObjectName("CardHint")
        note.setWordWrap(True)
        hl.addWidget(note)
        hl.addStretch(1)
        tabs.addTab(hot_tab, "全局热键")

        actions = QHBoxLayout()
        save = QPushButton("保存并重启管线")
        save.setObjectName("PrimaryButton")
        save.clicked.connect(self._save_input_settings)
        reset = QPushButton("恢复默认设置")
        reset.setObjectName("GhostButton")
        reset.clicked.connect(self._reset_all_settings)
        self.input_status = QLabel("")
        self.input_status.setObjectName("CardHint")
        actions.addWidget(save)
        actions.addWidget(reset)
        actions.addWidget(self.input_status, 1)
        lay.addLayout(actions)
        return page

    # ================================================================== 诊断页
    def _build_diagnostics(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        top = QHBoxLayout()
        top.setSpacing(14)
        perf_card, pl = card()
        pl.addWidget(card_title("运行指标"))
        form = QFormLayout()
        for key, label in (
            ("state", "状态"),
            ("fps", "帧率"),
            ("infer", "推理耗时"),
            ("latency", "端到端延迟"),
            ("dropped", "读帧失败"),
            ("source", "输入源"),
            ("backend", "输入后端"),
            ("model", "模型文件"),
            ("calibration", "校准"),
            ("ui_mode", "前台状态"),
            ("hotkeys", "全局热键"),
        ):
            value = QLabel("—")
            value.setObjectName("BodyText")
            value.setWordWrap(True)
            self._diag_labels[key] = value
            form.addRow(label, value)
        pl.addLayout(form)
        top.addWidget(perf_card, 3)
        counter_card, cl = card()
        cl.addWidget(card_title("事件统计"))
        grid = QFormLayout()
        for key, label in (
            ("clicks", "左键单击"),
            ("double_clicks", "双击"),
            ("right_clicks", "右键"),
            ("drag_starts", "拖拽"),
            ("wheel_units", "滚轮单位"),
            ("pen_strokes", "落笔次数"),
            ("pauses", "暂停次数"),
            ("mode_switches", "模式切换"),
            ("lost_events", "手部丢失"),
            ("profiles_switched", "Profile 切换"),
        ):
            value = QLabel("0")
            value.setObjectName("BodyText")
            self._counter_labels[key] = value
            grid.addRow(label, value)
        cl.addLayout(grid)
        top.addWidget(counter_card, 2)
        lay.addLayout(top)
        log_card, log_layout = card()
        head = QHBoxLayout()
        head.addWidget(card_title("事件日志", "只记录手势与事件，不保存摄像头画面。"))
        head.addStretch(1)
        reset = QPushButton("重置统计")
        reset.clicked.connect(self.runtime.reset_counters)
        clear = QPushButton("清空日志")
        clear.clicked.connect(lambda: self.diag_log.clear())
        open_dir = QPushButton("打开数据目录")
        open_dir.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(user_data_dir()))))
        for b in (reset, clear, open_dir):
            head.addWidget(b)
        log_layout.addLayout(head)
        self.diag_log = LogList(max_items=500)
        self.diag_log.setMinimumHeight(220)
        log_layout.addWidget(self.diag_log)
        lay.addWidget(log_card, 1)
        return page

    # ================================================================== 关于页
    def _build_about(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        intro, il = card()
        il.addWidget(card_title("AirInk 隔空绘控", "基于 MediaPipe 的 Windows 隔空鼠标与绘画交互系统"))
        text = QLabel(
            "不是“又一个手势识别 Demo”，而是给 Windows 增加一层可校准、防误触、可暂停、能写能画的空中输入层。\n"
            "鼠标模式支持移动、左键单击/双击、按住拖拽、右键与滚轮；绘画模式把拇指-食指捏合映射为落笔/抬笔与笔压，"
            "既可在自有画板中绘制，也可作为“鼠标笔”在 Paint/Krita 等软件中绘制。"
        )
        text.setObjectName("BodyText")
        text.setWordWrap(True)
        il.addWidget(text)
        lay.addWidget(intro)
        feat, fl = card()
        fl.addWidget(card_title("核心特性"))
        for line in (
            "· 防误触状态机：滞回阈值、连续帧确认、位移/时长判定、冷却、手部丢失保护；",
            "· 安全闭环：张开手掌暂停、Ctrl+Alt+Q 急停、所有按键成对释放、启动默认暂停；",
            "· 五点透视校准：四角拟合单应矩阵，中心点校验误差；",
            "· One Euro / EMA 平滑，可调截止频率与灵敏度；",
            "· 前景应用 Profile：Explorer / 浏览器 / PPT → 鼠标，Paint / Krita → 绘画；",
            "· 悬浮 HUD：光标环、进度环、笔压弧、模式徽标、暂停/丢失提示，鼠标穿透；",
            "· 自有画板：压感笔宽、撤销/重做、清空、导出 PNG；",
            "· 诊断与评测：FPS、推理耗时、延迟、事件计数与日志；",
            "· 合成关键点回放与 JSONL 回放：无摄像头也能测试状态机与界面。",
        ):
            label = QLabel(line)
            label.setObjectName("BodyText")
            label.setWordWrap(True)
            fl.addWidget(label)
        lay.addWidget(feat)
        privacy, pl = card()
        pl.addWidget(card_title("隐私与伦理"))
        for line in (
            "· 所有识别在本机完成，不上传、不保存摄像头画面；调试录制默认关闭；",
            "· 日志只记录时间、手势与动作，不含人脸图像；",
            "· 邀请同学测试前说明用途并征得同意，不公开可识别信息；",
            "· 普通权限运行，不向管理员权限窗口注入（Windows UIPI 限制）；",
            "· 参考开源项目的公开思路，代码、架构、界面与测试均为自研。",
        ):
            label = QLabel(line)
            label.setObjectName("CardHint")
            label.setWordWrap(True)
            pl.addWidget(label)
        lay.addWidget(privacy)
        tech, tl = card()
        tl.addWidget(card_title("技术栈与致谢"))
        label = QLabel(
            "Python 3.10–3.12 · MediaPipe HandLandmarker（本地模型）· OpenCV · NumPy · PySide6（Qt 6）· "
            "PyYAML · Pillow · psutil · pytest · ctypes/SendInput · RegisterHotKey。\n"
            "致谢：One Euro Filter（Casiez 等, 2012）；MediaPipe Hands；参考项目 Gesture-Controlled-Virtual-Mouse、"
            "NonMouse、ai-virtual-mouse 的思路；许可证与参考链接见 THIRD_PARTY_NOTICES.md。"
        )
        label.setObjectName("CardHint")
        label.setWordWrap(True)
        tl.addWidget(label)
        lay.addWidget(tech)
        lay.addStretch(1)
        return page

    # ================================================================== 运行时信号
    def _connect_runtime(self) -> None:
        self.runtime.frame_ready.connect(self._on_frame)
        self.runtime.event_logged.connect(self._on_log)
        self.runtime.error.connect(self._on_error)
        self.runtime.mode_changed.connect(self._on_mode_changed)
        self.runtime.profile_changed.connect(self._on_profile_changed)
        self.runtime.canvas_event.connect(self._on_canvas_events)

    def _on_frame(self, packet) -> None:
        self._packet = packet
        tag = "LIVE · 本地处理" if packet.source_kind == "camera" else ""
        if packet.preview is not None:
            self.preview.set_preview(packet.preview, tag)
            self._preview_empty = False
        elif not self._preview_empty:
            if packet.source_kind == "camera":
                self.preview.set_placeholder("摄像头预览已关闭（可在“摄像头与输入”中开启）")
            else:
                self.preview.set_placeholder("等待输入源…")
            self._preview_empty = True
        label = packet.source_label or "输入源"
        if self.preview_pill.text() != label:
            self.preview_pill.set(label, "ok" if self.runtime.running else "muted")
        if self.frame_ready_needs_update(packet):
            self._update_header(packet)
        if self.stack.currentIndex() == 5:
            self.canvas_page.update_from_packet(packet)
        if self.stack.currentIndex() == 6:
            self._update_diag(packet)

    def frame_ready_needs_update(self, packet) -> bool:
        now = time.monotonic()
        if now - self._last_ui_update >= 0.08:
            self._last_ui_update = now
            return True
        return False

    def _update_header(self, packet) -> None:
        status = packet.status
        paused = bool(status.paused)
        suspended = bool(status.suspended)
        lost = bool(status.lost)
        if paused:
            tone = "danger" if status.pause_reason in ("emergency", "open_palm") else "warn"
            self.track_pill.set("已暂停", tone)
        elif suspended:
            self.track_pill.set("注入暂停", "warn")
        elif lost:
            self.track_pill.set("手部丢失", "warn")
        elif packet.status.hand_present:
            if packet.source_kind == "camera":
                self.track_pill.set("跟踪中", "ok")
            elif packet.source_kind == "synthetic":
                self.track_pill.set("演示运行", "ok")
            else:
                self.track_pill.set("回放运行", "ok")
        else:
            self.track_pill.set("未检测到手", "muted")
        gesture_tone = "danger" if paused else ("warn" if (suspended or lost) else "info")
        self.gesture_pill.set(f"手势：{status.gesture}", gesture_tone)
        self.fps_pill.set(f"{packet.fps:.0f} FPS", "muted")
        mode_label = "鼠标模式" if packet.mode == "mouse" else "绘画模式"
        self.mode_pill.set(mode_label, "info" if packet.mode == "mouse" else "warm")
        mode_color = ACCENT if packet.mode == "mouse" else ACCENT_WARM

        self.stat_mode.set_value(mode_label, "Ctrl+Alt+1 / 2 切换", mode_color)
        if paused:
            track_value = "已暂停"
            track_color = WARNING
        elif suspended:
            track_value = "注入暂停"
            track_color = WARNING
        elif lost:
            track_value = "手部丢失"
            track_color = DANGER
        elif packet.status.hand_present:
            track_value = "跟踪中"
            track_color = SUCCESS
        else:
            track_value = "等待手部"
            track_color = MUTED
        self.stat_track.set_value(track_value, packet.source_label or packet.source_kind, track_color)
        self.stat_gesture.set_value(status.gesture, f"姿态 {status.pose}" + (f" · 笔压 {status.pressure:.0%}" if packet.mode == "draw" else ""))
        self.stat_perf.set_value(f"{packet.fps:.0f} FPS", f"推理 {packet.infer_ms:.0f} ms · 延迟 {packet.latency_ms:.0f} ms", SUCCESS if packet.fps >= 20 else WARNING)

        if paused:
            injection = f"已暂停（{status.pause_reason}）"
        elif suspended:
            injection = "注入暂停（本应用窗口聚焦）"
        elif packet.ui_mode == CANVAS:
            injection = "画板直通（不向系统注入）"
        elif packet.ui_mode == BLOCKED:
            injection = "已暂停注入"
        else:
            injection = "正常注入"
        self.ov_injection.setText(injection)
        self.ov_mode.setText(mode_label)
        if packet.calibration_active:
            self.ov_calib.setText("五点校准已完成")
        else:
            self.ov_calib.setText("默认映射（未校准）")
        ui_text = {
            EXTERNAL: "系统输入目标（外部应用）",
            BLOCKED: "本应用窗口聚焦 → 暂停注入",
            CANVAS: "画板页面聚焦 → 直接绘制",
        }.get(packet.ui_mode, packet.ui_mode)
        self.ov_ui_mode.setText(ui_text)

        if paused:
            self._set_enable_button("启用输入", primary=True)
        else:
            self._set_enable_button("暂停输入", primary=False)
        self._sync_mode_radio(packet.mode)

    def _set_enable_button(self, text: str, primary: bool) -> None:
        for btn, local_primary in ((self.enable_btn, primary), (self.ov_enable_btn, primary)):
            if btn.text() != text:
                btn.setText(text)
            object_name = "PrimaryButton" if local_primary else "DangerButton"
            if btn.objectName() != object_name:
                btn.setObjectName(object_name)
                btn.style().unpolish(btn)
                btn.style().polish(btn)

    def _update_diag(self, packet) -> None:
        status = packet.status
        values = {
            "state": f"{status.state} · {status.gesture}",
            "fps": f"{packet.fps:.1f}",
            "infer": f"{packet.infer_ms:.1f} ms",
            "latency": f"{packet.latency_ms:.1f} ms",
            "dropped": str(packet.dropped),
            "source": packet.source_label or packet.source_kind,
            "calibration": "已校准" if packet.calibration_active else "未校准",
            "ui_mode": packet.ui_mode,
        }
        for key, value in values.items():
            label = self._diag_labels.get(key)
            if label is not None and label.text() != value:
                label.setText(value)
        for key, label in self._counter_labels.items():
            value = str(self.runtime.counters.get(key, 0))
            if label.text() != value:
                label.setText(value)

    def _on_log(self, line: str) -> None:
        self.log_list.append_line(line)
        self.diag_log.append_line(line)
        self.statusBar().showMessage(line, 5000)

    def _on_error(self, message: str) -> None:
        now = time.monotonic()
        self._on_log(f"[错误] {message}")
        if message == self._last_error and now - self._last_error_time < 8.0:
            return
        self._last_error = message
        self._last_error_time = now
        QMessageBox.warning(self, "AirInk 提示", message)

    def _on_mode_changed(self, mode: str) -> None:
        self._sync_mode_radio(mode)
        if mode != "draw" and self.canvas_page.air_mode:
            self.canvas_page.stop_air_mode()
        self._update_canvas_request()
        self._refresh_calibration_labels() if self.stack.currentIndex() == 1 else None

    def _on_profile_changed(self, name: str) -> None:
        self.profile_status.setText(f"最近自动切换：{name}")

    def _on_canvas_events(self, events) -> None:
        if self.stack.currentIndex() == 5 and self.canvas_page.air_mode:
            self.canvas_page.handle_events(events)

    # ================================================================== 导航与操作
    def _go(self, index: int) -> None:
        if index < 0 or index >= self.stack.count():
            return
        self.stack.setCurrentIndex(index)
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)
        title, subtitle = PAGE_TITLES[index]
        self.page_title.setText(title)
        self.page_subtitle.setText(subtitle)
        self._current_page = index
        self._update_canvas_request()
        if index == 1:
            self._refresh_calibration_labels()
        elif index == 6:
            self._refresh_diag_static()
        elif index == 2:
            self._refresh_gesture_spins()
        elif index == 4:
            self._refresh_input_controls()

    def _update_canvas_request(self) -> None:
        enabled = self.stack.currentIndex() == 5 and self.canvas_page.air_mode
        self.runtime.set_canvas_input(enabled)

    def _on_canvas_air_changed(self, enabled: bool) -> None:
        if enabled:
            self.runtime.set_mode("draw", "画板")
        self._update_canvas_request()

    def toggle_input(self) -> None:
        fsm = self.runtime.fsm
        if fsm is None:
            return
        if fsm.paused:
            self.runtime.request_resume()
        else:
            self.runtime.request_pause("user")
        if self._packet is not None:
            self._update_header(self._packet)

    def resume_input(self) -> None:
        self.runtime.request_resume()

    def pause_input(self) -> None:
        self.runtime.request_pause("user")

    def set_mode(self, mode: str, source: str = "界面") -> None:
        self.runtime.set_mode(mode, source)

    def undo_canvas(self) -> None:
        self.canvas_page.canvas.undo()

    def open_calibration_dialog(self) -> bool:
        dialog = CalibrationDialog(self.runtime, self.config_path, self)
        result = dialog.exec()
        dialog.deleteLater()
        self._refresh_calibration_labels()
        if result == QDialog.Accepted:
            self._save_current_config()
            return True
        return False

    # ================================================================== 配置/表单刷新
    def _refresh_all_controls(self) -> None:
        self._refresh_gesture_spins()
        self._refresh_calibration_labels()
        self._refresh_input_controls()
        self._refresh_mode_controls()
        self._refresh_diag_static()

    def _refresh_gesture_spins(self) -> None:
        cfg = self.cfg()
        self._syncing = True
        try:
            for name, spin in self._gesture_spins.items():
                value = getattr(cfg.gestures, name)
                if isinstance(spin, QSpinBox):
                    spin.setValue(int(value))
                else:
                    spin.setValue(float(value))
        finally:
            self._syncing = False

    def _refresh_calibration_labels(self) -> None:
        cal = self.runtime.calibration
        if cal is not None:
            self.cal_big.setText("校准已完成 ✓")
            self.cal_big.setStyleSheet("font-size: 24px; font-weight: 800; color: #34d399;")
            self.cal_detail.setText(
                f"中心点校验误差 {cal.center_error_px:.1f} px，角点平均误差 {cal.error_px:.1f} px。"
            )
        else:
            self.cal_big.setText("尚未校准")
            self.cal_big.setStyleSheet("font-size: 24px; font-weight: 800; color: #fb923c;")
            self.cal_detail.setText("未校准时使用默认映射（画面中央 80% 区域映射全屏）。")
        screen = self.runtime.screen
        monitor = self.cfg().mapping.monitor
        names = {"primary": "主显示器", "all": "全部显示器"}
        self.cal_monitor.setText(
            f"目标屏幕：{names.get(monitor, monitor)} · {screen.width}×{screen.height}（物理像素）"
        )
        self.cal_diagram.set_state(cal is not None, cal.center_error_px if cal else 0.0)

    def _refresh_input_controls(self) -> None:
        cfg = self.cfg()
        self._syncing = True
        try:
            self.source_combo.setCurrentIndex(max(0, self.source_combo.findData(cfg.tracking.source)))
            self.scenario_combo.setCurrentIndex(max(0, self.scenario_combo.findData(cfg.tracking.scenario)))
            self.replay_edit.setText(cfg.tracking.replay_file)
            self.cam_index.setValue(int(cfg.camera.index))
            self.cam_width.setValue(int(cfg.camera.width))
            self.cam_height.setValue(int(cfg.camera.height))
            self.cam_fps.setValue(int(cfg.camera.fps))
            self.cam_mirror.setChecked(bool(cfg.camera.mirror))
            self.cam_preview.setChecked(bool(cfg.camera.preview))
            self.monitor_combo.setCurrentIndex(max(0, self.monitor_combo.findData(cfg.mapping.monitor)))
            self.comfort_spin.setValue(float(cfg.mapping.comfort))
            self.smoothing_combo.setCurrentIndex(max(0, self.smoothing_combo.findData(cfg.mapping.smoothing)))
            self.oe_min.setValue(float(cfg.mapping.one_euro.min_cutoff))
            self.oe_beta.setValue(float(cfg.mapping.one_euro.beta))
            self.oe_d.setValue(float(cfg.mapping.one_euro.d_cutoff))
            self.ema_alpha.setValue(float(cfg.mapping.ema_alpha))
            self.hud_check.setChecked(bool(cfg.ui.hud))
            self.hud_opacity.setValue(float(cfg.ui.hud_opacity))
            self.hud_scale.setValue(float(cfg.ui.hud_scale))
            self.skeleton_check.setChecked(bool(cfg.ui.show_skeleton))
            self.pause_own_check.setChecked(bool(cfg.security.pause_on_own_window))
            self.start_paused_check.setChecked(bool(cfg.security.start_paused))
            for key, edit in self.hotkey_edits.items():
                edit.setText(getattr(cfg.hotkeys, key))
        finally:
            self._syncing = False
        self._update_source_fields()

    def _update_source_fields(self) -> None:
        if not hasattr(self, "camera_group"):
            return
        source = self.source_combo.currentData()
        self.camera_group.setEnabled(source == "camera")
        self.synthetic_group.setEnabled(source == "synthetic")
        self.replay_group.setEnabled(source == "replay")

    def _refresh_mode_controls(self) -> None:
        cfg = self.cfg()
        self._syncing = True
        try:
            self.mode_mouse_radio.setChecked(cfg.mode == "mouse")
            self.mode_draw_radio.setChecked(cfg.mode == "draw")
            self.auto_profile.setChecked(bool(cfg.auto_profile))
            self._populate_profile_table()
        finally:
            self._syncing = False

    def _sync_mode_radio(self, mode: str) -> None:
        self._syncing = True
        try:
            self.mode_mouse_radio.setChecked(mode == "mouse")
            self.mode_draw_radio.setChecked(mode == "draw")
        finally:
            self._syncing = False

    def _populate_profile_table(self) -> None:
        cfg = self.cfg()
        self.profile_table.setRowCount(0)
        for name, prof in cfg.profiles.items():
            row = self.profile_table.rowCount()
            self.profile_table.insertRow(row)
            values = [
                name,
                ", ".join(prof.match_process),
                prof.mode,
                prof.target,
                prof.match_title,
            ]
            for col, value in enumerate(values):
                self.profile_table.setItem(row, col, QTableWidgetItem(str(value)))

    def _browse_replay(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择关键点回放 JSONL", str(Path.cwd()), "JSONL 文件 (*.jsonl);;所有文件 (*)"
        )
        if path:
            self.replay_edit.setText(path)

    def _refresh_diag_static(self) -> None:
        cfg = self.cfg()
        model = resolve_model_path(cfg.tracking.model_path)
        if "model" in self._diag_labels:
            self._diag_labels["model"].setText(
                f"{model}（{'存在' if model.exists() else '缺失，请运行 scripts/download_model.py'}）"
            )
        if "backend" in self._diag_labels:
            self._diag_labels["backend"].setText(type(self.runtime.executor.backend).__name__)
        if "source" in self._diag_labels:
            self._diag_labels["source"].setText(self.runtime.source_label or cfg.tracking.source)

    def set_hotkey_status(self, text: str) -> None:
        if "hotkeys" in self._diag_labels:
            self._diag_labels["hotkeys"].setText(text)

    def handle_hotkey(self, name: str) -> None:
        if name == "pause":
            self.toggle_input()
        elif name == "emergency":
            self.runtime.request_pause("emergency")
        elif name in ("mouse", "draw"):
            self.runtime.set_mode(name, "热键")
        elif name == "undo":
            self.undo_canvas()

    def handle_hotkey_error(self, name: str, message: str) -> None:
        self._on_log(f"[热键] {name} 注册失败：{message}")
        self.set_hotkey_status(f"注册失败：{message}")

    # ================================================================== 槽函数
    def _on_mode_radio(self, mode: str, checked: bool) -> None:
        if not checked or self._syncing:
            return
        if self.runtime.fsm is not None and self.runtime.fsm.mode != mode:
            self.runtime.set_mode(mode, "界面")
        self._save_current_config()

    def _on_auto_profile_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.cfg().auto_profile = bool(checked)
        self._save_current_config()

    def _save_current_config(self) -> None:
        try:
            save_config(self.cfg(), self.config_path)
        except Exception as exc:
            QMessageBox.warning(self, "AirInk", f"保存配置失败: {exc}")
            return
        self.config_saved.emit()

    def _save_gestures(self) -> None:
        values = {}
        for name, spin in self._gesture_spins.items():
            if isinstance(spin, QSpinBox):
                values[name] = int(spin.value())
            else:
                values[name] = float(spin.value())
        try:
            new_cfg = dataclasses.replace(self.cfg().gestures, **values)
        except (ConfigError, ValueError) as exc:
            QMessageBox.warning(self, "手势参数无效", str(exc))
            return
        self.runtime.set_thresholds(new_cfg)
        self.cfg().gestures = new_cfg
        self._save_current_config()
        self.gesture_status.setText("参数已保存并立即生效。")

    def _reset_gestures(self) -> None:
        default = reset_to_defaults().gestures
        self.runtime.set_thresholds(default)
        self.cfg().gestures = default
        self._refresh_gesture_spins()
        self._save_current_config()
        self.gesture_status.setText("已恢复默认手势参数。")

    def _save_input_settings(self) -> None:
        new_cfg = copy.deepcopy(self.cfg())
        new_cfg.tracking.source = str(self.source_combo.currentData())
        new_cfg.tracking.scenario = str(self.scenario_combo.currentData())
        new_cfg.tracking.replay_file = self.replay_edit.text().strip()
        new_cfg.camera.index = int(self.cam_index.value())
        new_cfg.camera.width = int(self.cam_width.value())
        new_cfg.camera.height = int(self.cam_height.value())
        new_cfg.camera.fps = int(self.cam_fps.value())
        new_cfg.camera.mirror = self.cam_mirror.isChecked()
        new_cfg.camera.preview = self.cam_preview.isChecked()
        old_monitor = self.cfg().mapping.monitor
        new_monitor = str(self.monitor_combo.currentData())
        new_cfg.mapping.monitor = new_monitor
        if new_monitor != old_monitor:
            new_cfg.mapping.calibration = None
        new_cfg.mapping.comfort = float(self.comfort_spin.value())
        new_cfg.mapping.smoothing = str(self.smoothing_combo.currentData())
        new_cfg.mapping.one_euro.min_cutoff = float(self.oe_min.value())
        new_cfg.mapping.one_euro.beta = float(self.oe_beta.value())
        new_cfg.mapping.one_euro.d_cutoff = float(self.oe_d.value())
        new_cfg.mapping.ema_alpha = float(self.ema_alpha.value())
        new_cfg.ui.hud = self.hud_check.isChecked()
        new_cfg.ui.hud_opacity = float(self.hud_opacity.value())
        new_cfg.ui.hud_scale = float(self.hud_scale.value())
        new_cfg.ui.show_skeleton = self.skeleton_check.isChecked()
        new_cfg.security.pause_on_own_window = self.pause_own_check.isChecked()
        new_cfg.security.start_paused = self.start_paused_check.isChecked()
        try:
            for key, edit in self.hotkey_edits.items():
                text = edit.text().strip()
                parse_hotkey(text)
                setattr(new_cfg.hotkeys, key, text)
            new_cfg.validate()
        except (ValueError, ConfigError) as exc:
            QMessageBox.warning(self, "设置无效", str(exc))
            return
        if not new_cfg.tracking.replay_file and new_cfg.tracking.source == "replay":
            QMessageBox.warning(self, "设置无效", "回放源需要填写 JSONL 文件路径。")
            return
        try:
            save_config(new_cfg, self.config_path)
        except Exception as exc:
            QMessageBox.warning(self, "保存配置失败", str(exc))
            return
        self.runtime.reload_config(new_cfg)
        self._refresh_all_controls()
        self.config_saved.emit()
        self.input_status.setText("已保存配置并重启管线（默认回到暂停状态）。")
        self.runtime.state_changed.emit("config")

    def _reset_all_settings(self) -> None:
        answer = QMessageBox.question(
            self,
            "恢复默认设置",
            "将恢复所有默认设置（包括 Profile 与校准）。确定继续吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        new_cfg = reset_to_defaults()
        try:
            save_config(new_cfg, self.config_path)
        except Exception as exc:
            QMessageBox.warning(self, "保存配置失败", str(exc))
            return
        self.runtime.reload_config(new_cfg)
        self._refresh_all_controls()
        self.config_saved.emit()
        self.input_status.setText("已恢复默认设置并重启管线。")

    def _clear_calibration(self) -> None:
        if self.runtime.calibration is None:
            return
        answer = QMessageBox.question(
            self,
            "清除校准",
            "清除后将使用默认映射（画面中央舒适区映射全屏）。确定清除吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.runtime.set_calibration(None)
        self._save_current_config()
        self._refresh_calibration_labels()

    def _add_profile_row(self) -> None:
        row = self.profile_table.rowCount()
        self.profile_table.insertRow(row)
        name = f"profile{row + 1}"
        values = [name, "", "mouse", "system", ""]
        for col, value in enumerate(values):
            self.profile_table.setItem(row, col, QTableWidgetItem(value))

    def _delete_profile_rows(self) -> None:
        rows = sorted({index.row() for index in self.profile_table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for row in rows:
            self.profile_table.removeRow(row)

    def _save_profiles(self) -> None:
        profiles: dict[str, ProfileConfig] = {}
        for row in range(self.profile_table.rowCount()):
            def cell(col: int) -> str:
                item = self.profile_table.item(row, col)
                return item.text().strip() if item is not None else ""

            name = cell(0)
            if not name:
                QMessageBox.warning(self, "Profile 无效", f"第 {row + 1} 行缺少名称。")
                return
            if name in profiles:
                QMessageBox.warning(self, "Profile 无效", f"Profile 名称重复：{name}")
                return
            processes = [p.strip() for p in cell(1).replace("，", ",").split(",") if p.strip()]
            mode = cell(2).lower()
            target = cell(3).lower()
            if mode not in ("mouse", "draw"):
                QMessageBox.warning(self, "Profile 无效", f"{name} 的模式必须是 mouse 或 draw。")
                return
            if target not in ("system", "external"):
                QMessageBox.warning(self, "Profile 无效", f"{name} 的目标必须是 system 或 external。")
                return
            profiles[name] = ProfileConfig(
                match_process=processes, mode=mode, target=target, match_title=cell(4)
            )
        self.cfg().profiles = profiles
        self._save_current_config()
        self.profile_status.setText("Profile 已保存。")

    # ================================================================== 窗口事件
    def set_tray_enabled(self, enabled: bool) -> None:
        self._tray_enabled = bool(enabled)

    def show_wizard(self) -> None:
        dialog = WizardDialog(self, self)
        dialog.exec()
        dialog.deleteLater()
        self._refresh_calibration_labels()

    def quit_app(self) -> None:
        self._force_quit = True
        try:
            self.runtime.shutdown()
        except Exception:
            pass
        self.close()
        QApplication.instance().quit()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._tray_enabled and not self._force_quit:
            event.ignore()
            self.hide()
            self.hidden_to_tray.emit()
            return
        try:
            self.runtime.shutdown()
        except Exception:
            pass
        super().closeEvent(event)
        app = QApplication.instance()
        if app is not None:
            app.quit()
