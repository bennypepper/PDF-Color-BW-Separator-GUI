"""Floating Liquid Glass Popovers and Modal Dialogs (Export, Settings, Lightbox, About)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from pdf_separator import __app_name__, __version__
from pdf_separator.engine import ClassificationSummary
from pdf_separator.gui.controls import SegmentedControl, ToggleSwitch
from pdf_separator.gui.glass import FloatingGlass
from pdf_separator.gui.icons import create_app_icon_pixmap
from pdf_separator.gui.theme import ThemeTokens


class GlassPopover(QDialog):
    """Lightweight floating glass menu / ranges popover anchored to a toolbar button."""

    def __init__(self, tokens: ThemeTokens, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._glass = FloatingGlass(tokens, role="popover", radius=14)
        outer.addWidget(self._glass)

        self._lay = QVBoxLayout(self._glass)
        self._lay.setContentsMargins(8, 8, 8, 8)
        self._lay.setSpacing(2)
        self.setMinimumWidth(230)

    def add_item(
        self,
        label: str,
        callback: Callable[[], None],
        *,
        right_text: str = "",
        enabled: bool = True,
    ) -> None:
        btn = QPushButton()
        btn.setProperty("variant", "menuItem")
        btn.setEnabled(enabled)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)

        row = QHBoxLayout(btn)
        row.setContentsMargins(10, 0, 10, 0)
        row.setSpacing(16)
        l_lbl = QLabel(label)
        l_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        row.addWidget(l_lbl)
        row.addStretch(1)
        if right_text:
            r_lbl = QLabel(right_text)
            r_lbl.setProperty("role", "note")
            r_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            row.addWidget(r_lbl)

        def _trigger() -> None:
            self.accept()
            callback()

        btn.clicked.connect(_trigger)
        self._lay.addWidget(btn)

    def add_info_block(self, title: str, detail: str) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
        d_lbl = QLabel(detail)
        d_lbl.setProperty("role", "note")
        d_lbl.setWordWrap(True)
        lay.addWidget(t_lbl)
        lay.addWidget(d_lbl)
        self._lay.addWidget(w)

    def add_separator(self) -> None:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {self._tokens.line}; border: none; margin: 4px 0;")
        self._lay.addWidget(line)

    def show_anchored(self, anchor: QWidget, *, center: bool = False) -> None:
        self.adjustSize()
        pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 6))
        if center:
            x = pos.x() + (anchor.width() - self.width()) // 2
        else:
            x = pos.x() + anchor.width() - self.width()
        y = pos.y()
        screen = anchor.screen().availableGeometry() if anchor.screen() else None
        if screen is not None:
            x = max(screen.left() + 8, min(screen.right() - self.width() - 8, x))
            if y + self.height() > screen.bottom() - 8:
                y = max(screen.top() + 8, anchor.mapToGlobal(QPoint(0, 0)).y() - self.height() - 6)
        self.move(x, y)
        self.exec()


class ExportDialog(QDialog):
    """Unified Export PDFs dialog (Both / Color only / B&W only + grayscale toggle + review note)."""

    def __init__(
        self,
        tokens: ThemeTokens,
        summary: ClassificationSummary,
        *,
        grayscale_default: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export PDFs")
        self.setFixedWidth(440)
        self._tokens = tokens
        self._choice = "both"

        self.setStyleSheet(f"QDialog {{ background-color: {tokens.solid_surface}; }}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)

        title = QLabel("Export PDFs")
        title.setProperty("role", "h2")
        lay.addWidget(title)

        self._group = QButtonGroup(self)
        has_color = len(summary.color_pages) > 0
        has_bw = len(summary.bw_pages) > 0

        options = [
            (
                "both",
                "Both files",
                "Color and B&W as two separate PDFs",
                has_color and has_bw,
            ),
            (
                "color",
                f"Color only ({len(summary.color_pages)} pages)",
                summary.color_ranges_text,
                has_color,
            ),
            (
                "bw",
                f"B&W only ({len(summary.bw_pages)} pages)",
                summary.bw_ranges_text,
                has_bw,
            ),
        ]

        default_key = "both" if (has_color and has_bw) else ("color" if has_color else "bw")
        self._choice = default_key

        for idx, (key, heading, sub, enabled) in enumerate(options):
            card = QFrame()
            card.setObjectName("exportOptCard")
            card.setStyleSheet(
                f"QFrame#exportOptCard {{ background-color: {tokens.fill}; border-radius: 12px; }}"
            )
            c_lay = QHBoxLayout(card)
            c_lay.setContentsMargins(12, 9, 12, 9)
            c_lay.setSpacing(10)

            rb = QRadioButton()
            rb.setEnabled(enabled)
            rb.setChecked(key == default_key)
            rb.toggled.connect(lambda checked, k=key: self._on_choice(k) if checked else None)
            self._group.addButton(rb, idx)
            c_lay.addWidget(rb, 0, Qt.AlignmentFlag.AlignTop)

            txt = QVBoxLayout()
            txt.setSpacing(1)
            h_lbl = QLabel(heading)
            h_lbl.setStyleSheet("font-weight: 600;")
            s_lbl = QLabel(sub if len(sub) <= 68 else sub[:65] + "...")
            s_lbl.setProperty("role", "note")
            s_lbl.setWordWrap(True)
            txt.addWidget(h_lbl)
            txt.addWidget(s_lbl)
            c_lay.addLayout(txt, 1)
            lay.addWidget(card)

        gray_row = QHBoxLayout()
        gray_lbl = QLabel("Convert B&W file to grayscale")
        self._sw_gray = ToggleSwitch(tokens)
        self._sw_gray.setChecked(grayscale_default)
        self._sw_gray.setEnabled(default_key != "color")
        gray_row.addWidget(gray_lbl)
        gray_row.addStretch(1)
        gray_row.addWidget(self._sw_gray)
        lay.addLayout(gray_row)

        r_count = len(summary.review_pages)
        if r_count > 0:
            warn = QLabel(
                f"{r_count} {'page needs' if r_count == 1 else 'pages need'} review. "
                f"Check {'it' if r_count == 1 else 'them'} before printing."
            )
            warn.setStyleSheet(
                f"background-color: {tokens.warn_bg}; color: {tokens.warn};"
                "border-radius: 10px; padding: 8px 12px; font-size: 12px; font-weight: 600;"
            )
            warn.setWordWrap(True)
            lay.addWidget(warn)

        actions = QHBoxLayout()
        actions.addStretch(1)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setProperty("variant", "quiet")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)

        btn_export = QPushButton("Export")
        btn_export.setProperty("variant", "primary")
        btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_export.setEnabled(has_color or has_bw)
        btn_export.clicked.connect(self.accept)

        actions.addWidget(btn_cancel)
        actions.addWidget(btn_export)
        lay.addLayout(actions)

    def _on_choice(self, key: str) -> None:
        self._choice = key
        self._sw_gray.setEnabled(key != "color")

    @property
    def selected_mode(self) -> str:
        return self._choice  # "both", "color", or "bw"

    @property
    def convert_grayscale(self) -> bool:
        return self._sw_gray.isChecked() and self._choice != "color"


class SettingsDialog(QDialog):
    """Settings dialog with System/Light/Dark theme, macOS 27 Glass slider, and Solid fallback."""

    themePrefChanged = Signal(str)  # "system", "light", "dark"
    glassTintChanged = Signal(float)  # 0.45 .. 0.95
    reduceTransparencyChanged = Signal(bool)

    def __init__(
        self,
        tokens: ThemeTokens,
        *,
        theme_pref: str,
        tint: float,
        solid: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setFixedWidth(400)
        self._tokens = tokens
        self.setStyleSheet(f"QDialog {{ background-color: {tokens.solid_surface}; }}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)

        title = QLabel("Settings")
        title.setProperty("role", "h2")
        lay.addWidget(title)

        lbl_t = QLabel("Theme")
        lbl_t.setProperty("role", "h3")
        lay.addWidget(lbl_t)

        self._seg_theme = SegmentedControl(
            tokens,
            [("system", "System"), ("light", "Light"), ("dark", "Dark")],
        )
        self._seg_theme.set_active(theme_pref)
        self._seg_theme.changed.connect(self.themePrefChanged.emit)
        lay.addWidget(self._seg_theme)

        lbl_g = QLabel("Glass appearance")
        lbl_g.setProperty("role", "h3")
        lay.addWidget(lbl_g)

        self._sl_tint = QSlider(Qt.Orientation.Horizontal)
        self._sl_tint.setRange(20, 92)
        self._sl_tint.setValue(int(round(tint * 100)))
        self._sl_tint.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sl_tint.valueChanged.connect(lambda v: self.glassTintChanged.emit(v / 100.0))
        lay.addWidget(self._sl_tint)

        end_row = QHBoxLayout()
        l_clear = QLabel("Clear")
        l_clear.setProperty("role", "note")
        l_tinted = QLabel("Tinted")
        l_tinted.setProperty("role", "note")
        end_row.addWidget(l_clear)
        end_row.addStretch(1)
        end_row.addWidget(l_tinted)
        lay.addLayout(end_row)

        sol_row = QHBoxLayout()
        sol_lbl = QLabel("Reduce transparency")
        self._sw_solid = ToggleSwitch(tokens)
        self._sw_solid.setChecked(solid)
        self._sw_solid.toggled.connect(self.reduceTransparencyChanged.emit)
        sol_row.addWidget(sol_lbl)
        sol_row.addStretch(1)
        sol_row.addWidget(self._sw_solid)
        lay.addLayout(sol_row)

        actions = QHBoxLayout()
        actions.addStretch(1)
        btn_done = QPushButton("Done")
        btn_done.setProperty("variant", "primary")
        btn_done.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_done.clicked.connect(self.accept)
        actions.addWidget(btn_done)
        lay.addLayout(actions)

    def refresh_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.setStyleSheet(f"QDialog {{ background-color: {tokens.solid_surface}; }}")
        self._seg_theme.set_tokens(tokens)
        self._sw_solid.set_tokens(tokens)


class LargePreviewDialog(QDialog):
    """Full-height large page inspection dialog (triggered by double-click, Space, or Enlarge)."""

    def __init__(
        self,
        tokens: ThemeTokens,
        page_num: int,
        png_bytes: bytes,
        *,
        highlight: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Page {page_num} Preview" + (" (Highlight color)" if highlight else ""))
        self.resize(680, 820)
        self.setStyleSheet(f"QDialog {{ background-color: {tokens.canvas}; }}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(10)

        self._img_lbl = QLabel()
        self._img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pix = QPixmap()
        if png_bytes:
            self._pix.loadFromData(png_bytes, "PNG")
        lay.addWidget(self._img_lbl, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_close = QPushButton("Close preview")
        btn_close.setProperty("variant", "primary")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)
        self._rescale()

    def _rescale(self) -> None:
        if not self._pix.isNull():
            scaled = self._pix.scaled(
                max(200, self.width() - 36),
                max(200, self.height() - 80),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._img_lbl.setPixmap(scaled)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rescale()


class AboutDialog(QDialog):
    """Clean About dialog with version, attribution, and shortcuts."""

    def __init__(self, tokens: ThemeTokens, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {__app_name__}")
        self.setFixedWidth(440)
        self.setStyleSheet(f"QDialog {{ background-color: {tokens.solid_surface}; }}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(create_app_icon_pixmap(48))
        hdr.addWidget(icon_lbl)

        col = QVBoxLayout()
        col.setSpacing(2)
        t1 = QLabel(__app_name__)
        t1.setProperty("role", "h2")
        t2 = QLabel(f"Version {__version__}")
        t2.setProperty("role", "note")
        col.addWidget(t1)
        col.addWidget(t2)
        hdr.addLayout(col, 1)
        lay.addLayout(hdr)

        body = QLabel(
            "Developed by Benny Pepper.\n\n"
            "Scans PDF pages across CPU cores, flags near-threshold pages for review, "
            "highlights detected color pixels, pairs two-sided printing sheets, and exports "
            "clean split PDFs or compact print ranges.\n\n"
            "Shortcuts:\n"
            "• Ctrl+O: Open PDF   • Ctrl+E: Export\n"
            "• Space / Double-Click: Enlarge page preview\n"
            "• Arrow keys: Step between pages\n\n"
            "Inspired by RicePasteM/Color-BW-Separator-for-PDF (MIT License)."
        )
        body.setProperty("role", "note")
        body.setWordWrap(True)
        lay.addWidget(body)

        actions = QHBoxLayout()
        actions.addStretch(1)
        btn = QPushButton("Close")
        btn.setProperty("variant", "primary")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self.accept)
        actions.addWidget(btn)
        lay.addLayout(actions)
