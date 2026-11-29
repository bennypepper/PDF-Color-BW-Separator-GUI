"""Tactile Stepped Parameter Slider with clear tick marks, step labels, and plain-English readouts."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from pdf_separator.gui.theme import GlassPalette


class GlassCheckBox(QCheckBox):
    """Crisp desktop squarish checkbox with custom-painted vector checkmark."""

    def __init__(self, text: str, palette: GlassPalette, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._palette = palette
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = QFontMetrics(self.font())
        return QSize(26 + fm.horizontalAdvance(self.text()) + 6, max(22, fm.height() + 4))

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = self._palette

        box_size = 16.0
        by = (self.height() - box_size) / 2.0
        box = QRectF(1.0, by, box_size, box_size)

        if self.isChecked():
            p.setPen(QPen(QColor(pal.accent), 1.4))
            p.setBrush(QColor(pal.accent))
            p.drawRoundedRect(box, 4.0, 4.0)
            # Crisp white vector checkmark
            check_pen = QPen(
                QColor("#FFFFFF"),
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            p.setPen(check_pen)
            p.drawLine(QPointF(box.left() + 3.6, box.top() + 8.3), QPointF(box.left() + 6.7, box.top() + 11.4))
            p.drawLine(QPointF(box.left() + 6.7, box.top() + 11.4), QPointF(box.left() + 12.6, box.top() + 4.8))
        else:
            bg = QColor(255, 255, 255, 190) if pal.mode == "light" else QColor(255, 255, 255, 28)
            border = QColor(15, 23, 42, 85) if pal.mode == "light" else QColor(248, 250, 252, 95)
            p.setPen(QPen(border, 1.4))
            p.setBrush(bg)
            p.drawRoundedRect(box, 4.0, 4.0)

        p.setPen(QColor(pal.ink_primary if self.isEnabled() else pal.ink_subtle))
        text_rect = QRectF(box.right() + 8.0, 0.0, self.width() - box.right() - 10.0, self.height())
        p.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.text())
        p.end()


class _SteppedTrack(QWidget):
    """Custom-painted squarish stepped slider rail with crisp tick lines & step labels."""

    stepChanged = Signal(int)

    def __init__(
        self,
        palette: GlassPalette,
        step_count: int,
        default_index: int,
        anchor_labels: dict[int, str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._step_count = max(2, step_count)
        self._default_index = max(0, min(self._step_count - 1, default_index))
        self._anchor_labels = anchor_labels
        self._index = self._default_index
        self._hovered = False
        self._dragging = False

        self.setMinimumHeight(40)
        self.setMaximumHeight(42)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    @property
    def index(self) -> int:
        return self._index

    def set_index(self, idx: int, emit: bool = False) -> None:
        clamped = max(0, min(self._step_count - 1, idx))
        if clamped != self._index:
            self._index = clamped
            self.update()
            if emit:
                self.stepChanged.emit(clamped)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self.update()

    def _x_bounds(self) -> tuple[float, float]:
        pad = 10.0
        return pad, max(pad + 1.0, float(self.width()) - pad)

    def _index_to_x(self, idx: int) -> float:
        x0, x1 = self._x_bounds()
        return x0 + (x1 - x0) * (idx / (self._step_count - 1))

    def _pos_to_index(self, x: float) -> int:
        x0, x1 = self._x_bounds()
        ratio = max(0.0, min(1.0, (x - x0) / (x1 - x0)))
        return int(round(ratio * (self._step_count - 1)))

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.set_index(self._pos_to_index(event.position().x()), emit=True)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self.set_index(self._pos_to_index(event.position().x()), emit=True)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key = event.key()
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            self.set_index(self._index - 1, emit=True)
            event.accept()
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            self.set_index(self._index + 1, emit=True)
            event.accept()
        elif key == Qt.Key.Key_Home:
            self.set_index(0, emit=True)
            event.accept()
        elif key == Qt.Key.Key_End:
            self.set_index(self._step_count - 1, emit=True)
            event.accept()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        x0, x1 = self._x_bounds()
        rail_y = 12.0
        rail_h = 4.0
        cur_x = self._index_to_x(self._index)

        # 1. Background rail
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._palette.track_bg))
        p.drawRoundedRect(QRectF(x0, rail_y - rail_h / 2, x1 - x0, rail_h), 2.0, 2.0)

        # 2. Active filled segment
        accent = QColor(self._palette.accent)
        p.setBrush(accent)
        if cur_x > x0:
            p.drawRoundedRect(QRectF(x0, rail_y - rail_h / 2, cur_x - x0, rail_h), 2.0, 2.0)

        # 3. Crisp vertical tick marks for EVERY discrete step
        for i in range(self._step_count):
            tx = self._index_to_x(i)
            is_default = i == self._default_index
            is_anchor = i in self._anchor_labels
            if is_default:
                tick_col = QColor(self._palette.tick_default_color)
                tick_h = 8.0
                pen_w = 1.8
            elif is_anchor:
                tick_col = QColor(self._palette.tick_color)
                tick_h = 6.5
                pen_w = 1.4
            else:
                tick_col = QColor(self._palette.tick_color)
                tick_col.setAlpha(int(tick_col.alpha() * 0.72))
                tick_h = 4.5
                pen_w = 1.0
            p.setPen(QPen(tick_col, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(tx, rail_y + 4.0), QPointF(tx, rail_y + 4.0 + tick_h))

        # 4. Anchor step text labels underneath ticks
        label_font = QFont(self.font())
        label_font.setPointSize(8)
        label_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(label_font)
        fm = QFontMetrics(label_font)
        label_y = int(rail_y + 23)

        for idx, text in self._anchor_labels.items():
            tx = self._index_to_x(idx)
            tw = fm.horizontalAdvance(text)
            if idx == 0:
                lx = int(x0)
            elif idx == self._step_count - 1:
                lx = int(x1 - tw)
            else:
                lx = int(max(x0, min(x1 - tw, tx - tw / 2)))
            col = QColor(self._palette.accent if idx == self._index else self._palette.ink_subtle)
            p.setPen(col)
            p.drawText(lx, label_y, text)

        # 5. Squarish tactile glass handle (12x16px, 4px radius)
        hw, hh = (13.0, 17.0) if (self._hovered or self._dragging or self.hasFocus()) else (12.0, 16.0)
        handle_rect = QRectF(cur_x - hw / 2, rail_y - hh / 2, hw, hh)
        if self.hasFocus() or self._dragging:
            halo = QColor(self._palette.accent)
            halo.setAlpha(68)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawRoundedRect(handle_rect.adjusted(-2.5, -2.5, 2.5, 2.5), 5.5, 5.5)

        p.setBrush(QColor(self._palette.handle_bg))
        p.setPen(QPen(QColor(self._palette.handle_border), 1.8))
        p.drawRoundedRect(handle_rect, 4.0, 4.0)

        # Crisp center grip groove line on the handle
        p.setPen(QPen(QColor(self._palette.handle_border), 1.1))
        p.drawLine(QPointF(cur_x, rail_y - 3.2), QPointF(cur_x, rail_y + 3.2))

        p.end()


class SteppedParameterSlider(QWidget):
    """Self-documenting stepped parameter control with value pill, level tag, ticks & helper copy."""

    valueChanged = Signal(object)

    def __init__(
        self,
        palette: GlassPalette,
        *,
        title: str,
        helper_text: str,
        steps: Sequence[int | float],
        default_value: int | float,
        value_formatter: Callable[[int | float], str],
        level_formatter: Callable[[int | float], str],
        anchor_indices: Sequence[int],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._steps = list(steps)
        self._value_formatter = value_formatter
        self._level_formatter = level_formatter
        self._default_index = self._nearest_index(default_value)

        anchor_labels = {
            idx: value_formatter(self._steps[idx])
            for idx in anchor_indices
            if 0 <= idx < len(self._steps)
        }

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 4)
        layout.setSpacing(3)

        # Header row: Title + Step Level Tag + Exact Value Pill
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)

        self._lbl_title = QLabel(title)
        self._lbl_title.setStyleSheet("font-weight: 700; font-size: 12px;")
        top.addWidget(self._lbl_title)

        top.addStretch(1)

        self._lbl_level = QLabel("")
        self._lbl_level.setProperty("role", "subtle")
        top.addWidget(self._lbl_level)

        self._lbl_value = QLabel("")
        self._lbl_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_value.setMinimumWidth(52)
        top.addWidget(self._lbl_value)

        layout.addLayout(top)

        # Stepped visual track with tick lines + step labels
        self._track = _SteppedTrack(
            palette,
            step_count=len(self._steps),
            default_index=self._default_index,
            anchor_labels=anchor_labels,
        )
        self._track.stepChanged.connect(self._on_step_changed)
        layout.addWidget(self._track)

        # Plain-English guidance line
        self._lbl_helper = QLabel(helper_text)
        self._lbl_helper.setProperty("role", "subtle")
        self._lbl_helper.setWordWrap(True)
        layout.addWidget(self._lbl_helper)

        self._apply_pill_style()
        self._refresh_labels()

    def _nearest_index(self, val: int | float) -> int:
        return min(range(len(self._steps)), key=lambda i: abs(self._steps[i] - val))

    @property
    def value(self) -> int | float:
        return self._steps[self._track.index]

    def set_value(self, val: int | float, emit: bool = False) -> None:
        idx = self._nearest_index(val)
        self._track.set_index(idx, emit=False)
        self._refresh_labels()
        if emit:
            self.valueChanged.emit(self.value)

    def reset_default(self) -> None:
        self._track.set_index(self._default_index, emit=True)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self._track.set_palette_tokens(palette)
        self._apply_pill_style()

    def _apply_pill_style(self) -> None:
        self._lbl_value.setStyleSheet(
            f"background-color: {self._palette.accent_soft_bg};"
            f"color: {self._palette.accent};"
            "border-radius: 4px;"
            "padding: 2px 7px;"
            "font-size: 11px;"
            "font-weight: 700;"
            "font-family: 'Cascadia Mono', 'Consolas', monospace;"
        )

    def _refresh_labels(self) -> None:
        val = self.value
        self._lbl_value.setText(self._value_formatter(val))
        self._lbl_level.setText(self._level_formatter(val))

    def _on_step_changed(self, _idx: int) -> None:
        self._refresh_labels()
        self.valueChanged.emit(self.value)


class SegmentedPresetBar(QWidget):
    """Squarish segmented preset selector (High | Balanced | Strict | Custom)."""

    presetSelected = Signal(str)

    def __init__(
        self,
        palette: GlassPalette,
        items: Sequence[tuple[str, str, str]],  # (key, label, tooltip)
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._buttons: dict[str, QPushButton] = {}
        self._active_key = "balanced"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)

        for key, label, tip in items:
            btn = QPushButton(label)
            btn.setProperty("variant", "segment")
            btn.setToolTip(tip)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self._on_click(k))
            layout.addWidget(btn, 1)
            self._buttons[key] = btn

        self._apply_container_style()
        self.set_active("balanced")

    def _apply_container_style(self) -> None:
        self.setStyleSheet(
            f"SegmentedPresetBar {{ background-color: {self._palette.track_bg};"
            f"border: 1px solid {self._palette.btn_border}; border-radius: 6px; }}"
        )

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self._apply_container_style()

    def set_active(self, key: str) -> None:
        self._active_key = key
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_click(self, key: str) -> None:
        if key == "custom":
            return
        self.set_active(key)
        self.presetSelected.emit(key)
