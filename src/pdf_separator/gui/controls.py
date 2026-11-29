"""Unified segmented controls, Apple-style toggle switches, and Liquid Glass lens sliders."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from pdf_separator.gui.theme import ThemeTokens, parse_qcolor


class ToggleSwitch(QCheckBox):
    """Clean 40x22px capsule switch matching the redesign mockup."""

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


class LiquidGlassSlider(QWidget):
    """Apple iOS 26 / macOS 27 Liquid Glass slider with smooth 6px track & refractive glass thumb.

    - At rest: sleek frosted white capsule thumb (26x17px) over a smooth 6px capsule track.
    - While hovering or dragging: expands into a crystal-clear refractive Liquid Glass lens
      capsule (34x22px) revealing the active accent track & inactive track directly through the
      glass with curved specular edge highlights (matching Apple's Volume Liquid Glass slider).
    - HiDPI-safe QPainter geometry (never squished or clipped by QSS at 125%/150%/200% scaling).
    """

    valueChanged = Signal(int)

    def __init__(
        self,
        tokens: ThemeTokens,
        *,
        minimum: int = 0,
        maximum: int = 100,
        value: int = 50,
        compact: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self._min = int(minimum)
        self._max = max(self._min + 1, int(maximum))
        self._val = max(self._min, min(self._max, int(value)))
        self._compact = compact
        self._hovered = False
        self._dragging = False
        self._lens = 0.0
        self._lens_anim = QVariantAnimation(self)
        self._lens_anim.setDuration(140)
        self._lens_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._lens_anim.valueChanged.connect(self._on_lens_step)

        h = 26 if compact else 30
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _on_lens_step(self, val: object) -> None:
        self._lens = float(val)
        self.update()

    def _animate_lens(self, target: float) -> None:
        if abs(self._lens - target) < 0.005:
            self._lens = target
            self.update()
            return
        self._lens_anim.stop()
        self._lens_anim.setStartValue(self._lens)
        self._lens_anim.setEndValue(target)
        self._lens_anim.start()

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.update()

    def setRange(self, minimum: int, maximum: int) -> None:  # noqa: N802
        self._min = int(minimum)
        self._max = max(self._min + 1, int(maximum))
        self._val = max(self._min, min(self._max, self._val))
        self.update()

    def value(self) -> int:
        return self._val

    def setValue(self, val: int) -> None:  # noqa: N802
        clamped = max(self._min, min(self._max, int(val)))
        if clamped != self._val:
            self._val = clamped
            self.update()
            self.valueChanged.emit(clamped)

    def _set_value_from_x(self, x: float) -> None:
        x0, x1 = self._track_bounds()
        ratio = max(0.0, min(1.0, (x - x0) / max(1.0, x1 - x0)))
        new_val = int(round(self._min + ratio * (self._max - self._min)))
        self.setValue(new_val)

    def _track_bounds(self) -> tuple[float, float]:
        pad = 15.0 if self._compact else 19.0
        return pad, max(pad + 1.0, float(self.width()) - pad)

    def _thumb_center_x(self) -> float:
        x0, x1 = self._track_bounds()
        ratio = (self._val - self._min) / float(self._max - self._min)
        return x0 + ratio * (x1 - x0)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self._animate_lens(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        if not self._dragging:
            self._animate_lens(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._animate_lens(1.0)
            self._set_value_from_x(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self._set_value_from_x(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            if not self._hovered:
                self._animate_lens(0.0)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        k = event.key()
        step = max(1, (self._max - self._min) // 25)
        if k in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            self.setValue(self._val - 1)
            event.accept()
        elif k in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            self.setValue(self._val + 1)
            event.accept()
        elif k == Qt.Key.Key_PageDown:
            self.setValue(self._val - step)
            event.accept()
        elif k == Qt.Key.Key_PageUp:
            self.setValue(self._val + step)
            event.accept()
        elif k == Qt.Key.Key_Home:
            self.setValue(self._min)
            event.accept()
        elif k == Qt.Key.Key_End:
            self.setValue(self._max)
            event.accept()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        t = self._tokens
        cy = self.height() / 2.0
        x0, x1 = self._track_bounds()
        cx = self._thumb_center_x()

        track_h = 5.0 if self._compact else 6.0
        track_r = track_h / 2.0
        track_rect = QRectF(x0 - track_r, cy - track_r, (x1 - x0) + track_h, track_h)

        # 1. Inactive translucent glass track
        inactive_col = QColor(255, 255, 255, 52) if t.mode == "dark" else QColor(20, 30, 45, 36)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(inactive_col)
        p.drawRoundedRect(track_rect, track_r, track_r)

        # 2. Smooth active accent track
        accent_col = QColor(t.accent)
        active_w = max(track_h, (cx - x0) + track_h)
        active_rect = QRectF(x0 - track_r, cy - track_r, active_w, track_h)
        p.setBrush(accent_col)
        p.drawRoundedRect(active_rect, track_r, track_r)

        # 3. Smooth morphing Apple Liquid Glass Capsule Thumb (0.0 frosted pill -> 1.0 refractive lens)
        lens = self._lens
        tw_rest = 22.0 if self._compact else 28.0
        th_rest = 15.0 if self._compact else 18.0
        tw_lens = 28.0 if self._compact else 36.0
        th_lens = 19.0 if self._compact else 24.0
        tw = tw_rest + (tw_lens - tw_rest) * lens
        th = th_rest + (th_lens - th_rest) * lens
        thumb = QRectF(cx - tw / 2.0, cy - th / 2.0, tw, th)
        tr = th / 2.0

        # Soft outer elevation shadow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, int((56 if t.mode == "dark" else 32) * (1.0 - 0.1 * lens))))
        p.drawRoundedRect(thumb.adjusted(0, 1.1, 0, 1.9), tr, tr)

        lens_path = QPainterPath()
        lens_path.addRoundedRect(thumb, tr, tr)

        if lens > 0.02:
            # Active / Hover refractive Liquid Glass lens: track magnified & visible through clear capsule
            p.save()
            p.setClipPath(lens_path)

            # Translucent glass body fill (blends cleanly with resting white pill during 140ms morph)
            glass_body = (
                QColor(22, 26, 32, int(146 * lens))
                if t.mode == "dark"
                else QColor(255, 255, 255, int(150 * lens))
            )
            p.fillPath(lens_path, glass_body)

            # Refracted magnified track passing right through the clear lens capsule
            mag_h = track_h + 2.6 * lens
            mag_r = mag_h / 2.0
            p.setBrush(
                QColor(255, 255, 255, int(68 * lens))
                if t.mode == "dark"
                else QColor(20, 30, 45, int(44 * lens))
            )
            p.drawRoundedRect(
                QRectF(thumb.left() - 2, cy - mag_r, thumb.width() + 4, mag_h), mag_r, mag_r
            )
            p.setBrush(accent_col)
            p.drawRoundedRect(
                QRectF(thumb.left() - 2, cy - mag_r, (cx - thumb.left()) + 5.0, mag_h),
                mag_r,
                mag_r,
            )

            # Upper & lower curved lens specular highlights (distinctive Apple Liquid Glass optics)
            top_bevel = QLinearGradient(thumb.topLeft(), QPointF(thumb.left(), thumb.top() + th * 0.42))
            top_bevel.setColorAt(0.0, QColor(255, 255, 255, int((135 if t.mode == "dark" else 200) * lens)))
            top_bevel.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillPath(lens_path, top_bevel)

            bot_bevel = QLinearGradient(
                QPointF(thumb.left(), thumb.bottom() - th * 0.34), thumb.bottomLeft()
            )
            bot_bevel.setColorAt(0.0, QColor(255, 255, 255, 0))
            bot_bevel.setColorAt(1.0, QColor(255, 255, 255, int((58 if t.mode == "dark" else 120) * lens)))
            p.fillPath(lens_path, bot_bevel)
            p.restore()

        if lens < 0.98:
            # Resting frosted luminous white pill (fades smoothly out as lens expands)
            alpha_rest = int(255 * (1.0 - lens))
            pill_grad = QLinearGradient(thumb.topLeft(), thumb.bottomLeft())
            c_top = QColor("#FFFFFF")
            c_top.setAlpha(alpha_rest)
            c_bot = QColor("#E8ECEF" if t.mode == "dark" else "#F3F5F8")
            c_bot.setAlpha(alpha_rest)
            pill_grad.setColorAt(0.0, c_top)
            pill_grad.setColorAt(1.0, c_bot)
            p.setBrush(pill_grad)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(lens_path)

        # Crisp capsule rim: transitions smoothly from subtle pill border -> chromatic Liquid Glass refraction rim
        if lens > 0.05:
            rim_grad = QLinearGradient(thumb.topLeft(), thumb.topRight())
            rim_left = QColor(t.accent)
            rim_left.setAlpha(int(235 * lens))
            rim_mid = QColor(255, 255, 255, int((205 if t.mode == "dark" else 235) * lens))
            rim_right = QColor(255, 255, 255, int(145 * lens))
            rim_grad.setColorAt(0.0, rim_left)
            rim_grad.setColorAt(0.45, rim_mid)
            rim_grad.setColorAt(1.0, rim_right)
            p.setPen(QPen(rim_grad, 1.45))
        else:
            p.setPen(
                QPen(
                    QColor(0, 0, 0, 26) if t.mode == "light" else QColor(255, 255, 255, 200),
                    0.9,
                )
            )
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(lens_path)

        p.end()


class SegmentedControl(QWidget):
    """Unified shared-track capsule segmented control."""

    changed = Signal(str)

    def __init__(
        self,
        tokens: ThemeTokens,
        items: Sequence[tuple[str, str]],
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
    """Single clean parameter row: Title + Output value + LiquidGlassSlider + 1 short note."""

    valueChanged = Signal(int)

    def __init__(
        self,
        tokens: ThemeTokens,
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
        lay.setSpacing(3)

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

        self._slider = LiquidGlassSlider(tokens, minimum=minimum, maximum=maximum, value=value)
        self._slider.valueChanged.connect(self._on_changed)
        lay.addWidget(self._slider)

        help_lbl = QLabel(note)
        help_lbl.setProperty("role", "note")
        help_lbl.setWordWrap(True)
        help_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        lay.addWidget(help_lbl)

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._slider.set_tokens(tokens)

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
