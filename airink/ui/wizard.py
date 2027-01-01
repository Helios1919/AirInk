"""首次使用向导：欢迎 → 输入源 → 校准 → 手势教学 → 完成."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .widgets import Chip, GestureTable, Pill, card


class WizardDialog(QDialog):
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.runtime = main_window.runtime
        self.setWindowTitle("AirInk 首次使用向导")
        self.setMinimumSize(820, 600)
        self.resize(900, 650)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(12)

        self.step_label = QLabel("")
        self.step_label.setObjectName("CardHint")
        root.addWidget(self.step_label)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages = [
            self._page_welcome(),
            self._page_source(),
            self._page_calibration(),
            self._page_gestures(),
            self._page_finish(),
        ]
        for page in self.pages:
            self.stack.addWidget(page)

        nav = QHBoxLayout()
        self.back_btn = QPushButton("上一步")
        self.back_btn.setObjectName("GhostButton")
        self.next_btn = QPushButton("下一步")
        self.next_btn.setObjectName("PrimaryButton")
        self.cancel_btn = QPushButton("稍后再说")
        self.cancel_btn.setObjectName("GhostButton")
        self.back_btn.clicked.connect(self._back)
        self.next_btn.clicked.connect(self._next)
        self.cancel_btn.clicked.connect(self.reject)
        nav.addWidget(self.cancel_btn)
        nav.addStretch(1)
        nav.addWidget(self.back_btn)
        nav.addWidget(self.next_btn)
        root.addLayout(nav)
        self._index = 0
        self._refresh()

    # ------------------------------------------------------------------ 页面
    def _page_welcome(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(16)
        title = QLabel("欢迎使用 AirInk 隔空绘控")
        title.setObjectName("PageTitle")
        lay.addWidget(title)
        sub = QLabel(
            "不是“又一个手势识别 Demo”——给 Windows 增加一层\n可校准、防误触、可暂停、能写能画的空中输入层。"
        )
        sub.setObjectName("BodyText")
        lay.addWidget(sub)
        f, fl = card()
        fl.addWidget(QLabel("本向导会带你完成："))
        for text in (
            "① 确认输入源（摄像头 / 合成演示 / 回放）",
            "② 五点透视校准：让食指尖准确落到屏幕的每个角落",
            "③ 认识核心手势与安全暂停方式",
            "④ 启用输入，开始隔空操作与绘画",
        ):
            label = QLabel(text)
            label.setObjectName("BodyText")
            fl.addWidget(label)
        hint = QLabel(
            "隐私说明：所有识别都在本机完成，不保存、不上传摄像头画面；日志只记录手势与事件。"
        )
        hint.setObjectName("CardHint")
        hint.setWordWrap(True)
        fl.addWidget(hint)
        lay.addWidget(f)
        lay.addStretch(1)
        return page

    def _page_source(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)
        title = QLabel("确认输入源")
        title.setObjectName("PageTitle")
        lay.addWidget(title)
        sub = QLabel(
            "默认使用摄像头与 MediaPipe HandLandmarker（本地模型）。\n"
            "如果只是演示界面或没有摄像头，可以在“摄像头与输入”中切换到“合成演示”或“关键点回放”。"
        )
        sub.setObjectName("BodyText")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        f, fl = card()
        self.source_status = QLabel("")
        self.source_status.setObjectName("StatValue")
        fl.addWidget(self.source_status)
        self.source_detail = QLabel("")
        self.source_detail.setObjectName("CardHint")
        self.source_detail.setWordWrap(True)
        fl.addWidget(self.source_detail)
        row = QHBoxLayout()
        retry = QPushButton("重新检测输入源")
        retry.clicked.connect(self._retry_source)
        row.addWidget(retry)
        row.addStretch(1)
        fl.addLayout(row)
        lay.addWidget(f)
        tips = QLabel(
            "摄像头提示：\n"
            "· 手距摄像头约 40~70cm，手掌完整出现在画面里；\n"
            "· 光线均匀，避免逆光；\n"
            "· 首次运行时 Windows 会弹出相机权限提示，请允许；\n"
            "· 若提示找不到模型，请先运行 python scripts/download_model.py。"
        )
        tips.setObjectName("CardHint")
        tips.setWordWrap(True)
        lay.addWidget(tips)
        lay.addStretch(1)
        return page

    def _page_calibration(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)
        title = QLabel("五点校准")
        title.setObjectName("PageTitle")
        lay.addWidget(title)
        sub = QLabel(
            "校准让“摄像头里的食指尖”和“屏幕像素”建立透视对应关系。\n"
            "进入校准后，把屏幕上的蓝色圆点移到高亮目标圆环内并保持约 0.5 秒。"
        )
        sub.setObjectName("BodyText")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        f, fl = card()
        self.calibration_status = QLabel("")
        self.calibration_status.setObjectName("StatValue")
        fl.addWidget(self.calibration_status)
        self.calibration_detail = QLabel("")
        self.calibration_detail.setObjectName("CardHint")
        self.calibration_detail.setWordWrap(True)
        fl.addWidget(self.calibration_detail)
        row = QHBoxLayout()
        start = QPushButton("开始五点校准")
        start.setObjectName("PrimaryButton")
        start.clicked.connect(self._start_calibration)
        row.addWidget(start)
        row.addStretch(1)
        fl.addLayout(row)
        lay.addWidget(f)
        lay.addStretch(1)
        return page

    def _page_gestures(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)
        title = QLabel("认识手势")
        title.setObjectName("PageTitle")
        lay.addWidget(title)
        f, fl = card()
        fl.addWidget(GestureTable("mouse"))
        lay.addWidget(f)
        safety, sl = card()
        sl.addWidget(QLabel("安全第一"))
        text = QLabel(
            "张开手掌 = 立即暂停（HUD 会变红并抬起所有按键）\n"
            "Ctrl+Alt+P = 暂停/恢复    Ctrl+Alt+Q = 急停\n"
            "Ctrl+Alt+1 / 2 = 切换鼠标 / 绘画模式\n"
            "本应用窗口在前台时不会向系统注入输入；自有画板除外。"
        )
        text.setObjectName("BodyText")
        text.setWordWrap(True)
        sl.addWidget(text)
        lay.addWidget(safety)
        lay.addStretch(1)
        return page

    def _page_finish(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(14)
        title = QLabel("准备就绪")
        title.setObjectName("PageTitle")
        lay.addWidget(title)
        sub = QLabel("关闭向导后，主窗口会回到概览页。所有参数都可在设置中调整。")
        sub.setObjectName("BodyText")
        lay.addWidget(sub)
        self.enable_check = QCheckBox("完成后立即启用输入")
        self.enable_check.setChecked(False)
        lay.addWidget(self.enable_check)
        f, fl = card()
        fl.addWidget(QLabel("常用入口"))
        for text in (
            "· 概览：状态、摄像头 / 回放预览、启用与暂停、最近事件",
            "· 校准：重新校准或清除校准数据",
            "· 手势与阈值：调整捏合、冷却、确认帧、滚动增益等参数",
            "· 模式与 Profile：按前景应用（Paint / Krita / 浏览器 / PPT）自动切换",
            "· 画板：自有画板，支持压感笔宽、撤销/重做、导出 PNG",
        ):
            label = QLabel(text)
            label.setObjectName("CardHint")
            label.setWordWrap(True)
            fl.addWidget(label)
        lay.addWidget(f)
        lay.addStretch(1)
        return page

    # ------------------------------------------------------------------ 导航
    def _refresh(self) -> None:
        self.step_label.setText(f"首次使用向导 · 第 {self._index + 1} / {len(self.pages)} 步")
        self.stack.setCurrentIndex(self._index)
        self.back_btn.setEnabled(self._index > 0)
        self.next_btn.setText("完成" if self._index == len(self.pages) - 1 else "下一步")
        if self._index == 1:
            self._refresh_source()
        elif self._index == 2:
            self._refresh_calibration()
        elif self._index == 3:
            self._refresh_source()

    def _back(self) -> None:
        if self._index > 0:
            self._index -= 1
            self._refresh()

    def _next(self) -> None:
        if self._index < len(self.pages) - 1:
            self._index += 1
            self._refresh()
            return
        if self.enable_check.isChecked():
            self.main_window.resume_input()
        self.accept()

    def _refresh_source(self) -> None:
        if self.runtime.running:
            self.source_status.setText(f"● {self.runtime.source_label or '输入源'} 已连接")
            self.source_detail.setText("输入源正在运行。可以在主界面预览区查看实时状态。")
        else:
            self.source_status.setText("○ 尚未启动输入源")
            self.source_detail.setText(
                "请检查输入源设置。如果使用摄像头，请确认权限、设备编号与模型文件。"
            )

    def _refresh_calibration(self) -> None:
        cal = self.runtime.calibration
        if cal is None:
            self.calibration_status.setText("尚未校准")
            self.calibration_detail.setText(
                "未校准也可以使用默认映射（画面中央 80% 区域映射全屏），但边角精度会差一些。"
            )
        else:
            self.calibration_status.setText("已完成校准 ✓")
            self.calibration_detail.setText(
                f"中心点校验误差 {cal.center_error_px:.1f} px，角点平均误差 {cal.error_px:.1f} px。"
            )

    def _retry_source(self) -> None:
        self.runtime.restart()
        self._refresh_source()

    def _start_calibration(self) -> None:
        ok = self.main_window.open_calibration_dialog()
        if ok:
            self._refresh_calibration()

    def accept(self) -> None:  # noqa: D401
        super().accept()
