"""Unified segmented controls, Apple-style toggle switches, and clean sliders."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from pdf_separator.gui.theme import ThemeTokens, parse_qcolor


class ToggleSwitch(QCheckBox):
    """Clean 40x22px capsule switch matching the HTML mockup's `.switch`."""

    def __init__(self, tokens: ThemeTokens, parent: QWidget | None = None) -> None:
        super().__init__("", parent)
        self._tokens = tokens
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(40, 22)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)

        track = QRectF(0, 0, 40, 22)
        if not self.isEnabled():
            bg = QColor("#7B818A")
            bg.setAlpha(110)
        elif self.isChecked():
            bg = QColor(self._tokens.accent)
        else:
            bg = QColor("#7B818A")
        p.setBrush(bg)
        p.drawRoundedRect(track, 11.0, 11.0)

        kx = 20.0 if self.isChecked() else 2.0
        knob = QRectF(kx, 2.0, 18.0, 18.0)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(knob)
        p.end()


class SegmentedControl(QWidget):
    """Unified shared-track capsule segmented control (`.seg` in the redesign mockup)."""

    changed = Signal(str)

    def __init__(
        self,
        tokens: ThemeTokens,
        items: Sequence[tuple[str, str]],  # (key, label)
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self._buttons: dict[str, QPushButton] = {}
        self._active_key: str = items[0][0] if items else ""
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(2)
        self.setFixedHeight(32)
        self.set_items(items, active_key=self._active_key)

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.update()

    def set_items(self, items: Sequence[tuple[str, str]], *, active_key: str | None = None) -> None:
        while self._layout.count():
            child = self._layout.takeAt(0)
            if child.widget() is not None:
                child.widget().deleteLater()
        self._buttons.clear()
        for key, label in items:
            btn = QPushButton(label)
            btn.setProperty("variant", "segBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self._on_click(k))
            self._layout.addWidget(btn, 1)
            self._buttons[key] = btn
        if active_key is not None:
            self.set_active(active_key)

    def update_label(self, key: str, label: str) -> None:
        if key in self._buttons:
            self._buttons[key].setText(label)

    def set_active(self, key: str) -> None:
        self._active_key = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    @property
    def active_key(self) -> str:
        return self._active_key

    def _on_click(self, key: str) -> None:
        if key == self._active_key:
            return
        self.set_active(key)
        self.changed.emit(key)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect, rect.height() / 2.0, rect.height() / 2.0)
        p.fillPath(path, parse_qcolor(self._tokens.fill))
        p.end()


class CleanSliderRow(QWidget):
    """Single clean parameter slider: Title + Output value + smooth slider + 1 short note."""

    valueChanged = Signal(int)

    def __init__(
        self,
        *,
        title: str,
        note: str,
        minimum: int,
        maximum: int,
        value: int,
        formatter,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._formatter = formatter
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 4)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: 500;")
        self._out = QLabel(formatter(value))
        self._out.setStyleSheet("font-weight: 600; font-variant-numeric: tabular-nums;")
        top.addWidget(lbl)
        top.addStretch(1)
        top.addWidget(self._out)
        lay.addLayout(top)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(minimum, maximum)
        self._slider.setValue(value)
        self._slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self._slider.valueChanged.connect(self._on_changed)
        lay.addWidget(self._slider)

        help_lbl = QLabel(note)
        help_lbl.setProperty("role", "note")
        help_lbl.setWordWrap(True)
        lay.addWidget(help_lbl)

    def set_value(self, value: int) -> None:
        self._slider.blockSignals(True)
        self._slider.setValue(value)
        self._out.setText(self._formatter(value))
        self._slider.blockSignals(False)

    @property
    def value(self) -> int:
        return self._slider.value()

    def _on_changed(self, v: int) -> None:
        self._out.setText(self._formatter(v))
        self.valueChanged.emit(v)
