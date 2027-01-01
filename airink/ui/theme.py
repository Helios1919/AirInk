"""界面主题：深色配色与紧凑控件样式."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

ACCENT = "#38bdf8"
ACCENT_WARM = "#fb923c"
SUCCESS = "#34d399"
WARNING = "#fbbf24"
DANGER = "#f87171"
TEXT = "#dbe7f3"
MUTED = "#7f93a6"

FONT_FAMILIES = [
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "Segoe UI",
    "Noto Sans CJK SC",
    "Noto Sans SC",
    "WenQuanYi Micro Hei",
    "PingFang SC",
]

STYLE = """
QMainWindow, QDialog, QWidget#AppRoot { background-color: #090e13; }
QWidget { color: #dbe7f3; }
QWidget#Sidebar { background-color: #0b1219; border-right: 1px solid #162330; }
QLabel#Brand { font-size: 23px; font-weight: 800; color: #f4f9fe; }
QLabel#BrandSub { color: #6d8295; font-size: 11px; letter-spacing: 1px; }
QLabel#NavSection { color: #4f6375; font-size: 11px; padding: 10px 12px 4px 12px; }
QPushButton#NavButton {
    text-align: left; padding: 10px 14px; border: 1px solid transparent;
    border-radius: 10px; color: #8ea1b4; background: transparent; font-size: 14px;
}
QPushButton#NavButton:hover { background: #101c27; color: #e8f2fb; }
QPushButton#NavButton:checked {
    background: #0f2737; color: #67d4ff; border: 1px solid #1b455d; font-weight: 600;
}
QFrame#Card { background: #0e161f; border: 1px solid #1a2734; border-radius: 14px; }
QFrame#InnerCard { background: #0b131b; border: 1px solid #172431; border-radius: 10px; }
QLabel#CardTitle { font-size: 14px; font-weight: 700; color: #e9f2fa; }
QLabel#CardHint { color: #7d909f; font-size: 12px; }
QLabel#PageTitle { font-size: 26px; font-weight: 800; color: #f3f8fd; }
QLabel#PageSubtitle { color: #7c90a2; font-size: 13px; }
QLabel#StatLabel { color: #7f93a6; font-size: 12px; }
QLabel#StatValue { font-size: 19px; font-weight: 700; color: #f2f7fc; }
QLabel#StatHint { color: #5f7487; font-size: 11px; }
QLabel#Chip {
    background: #0c161f; border: 1px solid #1c2c3c; border-radius: 7px;
    padding: 4px 9px; color: #a8c1d6; font-size: 11px;
}
QLabel#BodyText { color: #b9cadb; font-size: 13px; }
QLabel#MonoText { color: #9ec7e2; font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono"; font-size: 12px; }
QPushButton {
    background: #12202d; border: 1px solid #23394b; border-radius: 9px;
    padding: 8px 14px; color: #dbeaf7; font-size: 13px;
}
QPushButton:hover { background: #172c3d; border-color: #2e4d64; }
QPushButton:pressed { background: #0f1d29; }
QPushButton:disabled { color: #526476; background: #0d161e; border-color: #172330; }
QPushButton#PrimaryButton { background: #0e719f; border: 1px solid #1694cf; color: #ffffff; font-weight: 700; }
QPushButton#PrimaryButton:hover { background: #1284b8; }
QPushButton#DangerButton { background: #351517; border-color: #64252a; color: #ffb4b4; }
QPushButton#DangerButton:hover { background: #451a1d; }
QPushButton#GhostButton { background: transparent; border-color: #1f3040; color: #9cb0c2; }
QPushButton#GhostButton:hover { background: #101d28; color: #dbe7f3; }
QPushButton#ColorButton { border-radius: 9px; border: 2px solid #22384a; padding: 0px; }
QPushButton#ColorButton:checked { border: 2px solid #f4f9fe; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: #0b131b; border: 1px solid #1e2d3c; border-radius: 8px;
    padding: 6px 9px; color: #dbe7f3; selection-background-color: #155e85;
    min-height: 20px;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border-color: #2c7398; }
QComboBox::drop-down {
    subcontrol-origin: padding; subcontrol-position: top right; width: 24px;
    border-left: 1px solid #16222e;
}
QComboBox::down-arrow { image: url("{{CHEVRON_DOWN}}"); width: 10px; height: 10px; }
QComboBox QAbstractItemView {
    background: #0e161f; border: 1px solid #1e2d3c; selection-background-color: #153a50;
    outline: 0; color: #dbe7f3;
}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border; width: 18px; background: #12212e; border: none;
}
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-position: top right; border-top-right-radius: 7px; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-position: bottom right; border-bottom-right-radius: 7px; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url("{{CHEVRON_UP}}"); width: 8px; height: 8px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url("{{CHEVRON_DOWN}}"); width: 8px; height: 8px; }
QWidget:disabled { color: #52657a; }
QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
    color: #4b5e70; background: #0a1118; border-color: #15202c;
}
QCheckBox:disabled, QLabel:disabled, QGroupBox:disabled { color: #4e6174; }
QPushButton:disabled { color: #4f6072; }
QCheckBox { color: #c4d4e2; spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 5px; border: 1px solid #2a4155; background: #0b131b; }
QCheckBox::indicator:checked { background: #1d9dd6; border: 1px solid #67d4ff; }
QSlider::groove:horizontal { height: 5px; background: #162431; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #1b7ba5; border-radius: 3px; }
QSlider::handle:horizontal { width: 14px; background: #67d4ff; border: 2px solid #0b131b; margin: -6px 0; border-radius: 7px; }
QTableWidget, QListWidget, QTreeWidget {
    background: #0b131b; border: 1px solid #182633; border-radius: 10px;
    gridline-color: #15222f; color: #cfe0ee; alternate-background-color: #0d1720;
    selection-background-color: #143a50; selection-color: #eaf6ff;
}
QHeaderView::section {
    background: #0d1822; color: #7f97ab; border: none; border-bottom: 1px solid #1b2b39;
    padding: 7px 8px; font-size: 12px;
}
QTableWidget::item { padding: 4px 6px; }
QListWidget { padding: 6px; }
QListWidget::item { padding: 4px 6px; border-radius: 6px; }
QListWidget::item:selected { background: #123a50; }
QTabWidget::pane { border: 1px solid #182633; border-radius: 10px; top: -1px; }
QTabBar::tab {
    background: transparent; color: #7f93a6; padding: 9px 16px; margin-right: 4px;
    border: 1px solid transparent; border-top-left-radius: 8px; border-top-right-radius: 8px;
}
QTabBar::tab:selected { background: #101d28; color: #67d4ff; border-color: #1b3244; }
QTabBar::tab:hover { color: #dbe7f3; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #1e3244; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #2a465d; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0px; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #1e3244; border-radius: 4px; min-width: 30px; }
QGroupBox { border: 1px solid #182633; border-radius: 10px; margin-top: 12px; padding-top: 10px; color: #9fb3c5; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QToolTip { background: #16222e; border: 1px solid #2a4358; color: #dbe7f3; padding: 5px 8px; }
QStatusBar { background: #0b1219; color: #7f93a6; border-top: 1px solid #162330; }
QMenu { background: #0e161f; border: 1px solid #223444; padding: 5px; border-radius: 8px; }
QMenu::item { padding: 7px 26px 7px 16px; border-radius: 6px; color: #cfe0ee; }
QMenu::item:selected { background: #14364b; }
QMenu::separator { height: 1px; background: #1b2b39; margin: 5px 8px; }
"""


def apply_theme(app: QApplication) -> None:
    from pathlib import Path

    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#090e13"))
    palette.setColor(QPalette.WindowText, QColor(TEXT))
    palette.setColor(QPalette.Base, QColor("#0b131b"))
    palette.setColor(QPalette.AlternateBase, QColor("#0e161f"))
    palette.setColor(QPalette.ToolTipBase, QColor("#16222e"))
    palette.setColor(QPalette.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.Text, QColor(TEXT))
    palette.setColor(QPalette.Button, QColor("#12202d"))
    palette.setColor(QPalette.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.Highlight, QColor("#155e85"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.PlaceholderText, QColor("#5e7386"))
    app.setPalette(palette)
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPointSize(10)
    app.setFont(font)
    assets = Path(__file__).resolve().parents[2] / "assets"
    qss = (
        STYLE.replace("{{CHEVRON_DOWN}}", (assets / "chevron_down.png").as_posix())
        .replace("{{CHEVRON_UP}}", (assets / "chevron_up.png").as_posix())
    )
    app.setStyleSheet(qss)
