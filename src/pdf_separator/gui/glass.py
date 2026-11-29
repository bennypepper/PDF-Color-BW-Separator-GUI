"""Floating Liquid Glass surfaces that live-blur & refract real scrolling content beneath them.

Strict layer separation (Apple HIG):
- Content layer (canvas, thumbnail grid, page cards) stays quiet and non-glass.
- ONLY floating controls (top capsule toolbar, floating bottom summary/zoom capsules,
  floating right inspector, popovers, dialogs) use FloatingGlass.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QFrame, QWidget

from pdf_separator.gui.theme import ThemeTokens, parse_qcolor


def _box_blur_rgba(img_arr: np.ndarray, radius: int = 5, passes: int = 3) -> np.ndarray:
    """Fast O(N) separable 3-pass box blur (~14px Gaussian optical blur)."""
    arr = img_arr.astype(np.float32)
    h, w, _ = arr.shape
    k = 2 * radius + 1
    if h < k or w < k:
        return img_arr
    for _ in range(passes):
        padded = np.pad(arr, ((0, 0), (radius, radius), (0, 0)), mode="edge")
        csum = np.cumsum(padded, axis=1)
        csum = np.concatenate([np.zeros((h, 1, 4), dtype=np.float32), csum], axis=1)
        arr = (csum[:, k:, :] - csum[:, :-k, :]) / k

        padded = np.pad(arr, ((radius, radius), (0, 0), (0, 0)), mode="edge")
        csum = np.cumsum(padded, axis=0)
        csum = np.concatenate([np.zeros((1, w, 4), dtype=np.float32), csum], axis=0)
        arr = (csum[k:, :, :] - csum[:-k, :, :]) / k
    return np.clip(arr, 0, 255).astype(np.uint8)


def _saturate_rgba(img_arr: np.ndarray, factor: float = 1.70) -> np.ndarray:
    """Boost saturation (1.7x) so content refracted through glass stays rich, not muddy."""
    arr = img_arr.astype(np.float32)
    rgb = arr[:, :, :3]
    luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2])[:, :, None]
    out = arr.copy()
    out[:, :, :3] = np.clip(luma + factor * (rgb - luma), 0.0, 255.0)
    return out.astype(np.uint8)


def _edge_refract_rgba(img_arr: np.ndarray, bevel: int = 7, strength: float = 3.2) -> np.ndarray:
    """Subtle quadratic perimeter lens bending along the outer bevel of floating glass."""
    h, w, _ = img_arr.shape
    if h < 10 or w < 10:
        return img_arr
    ys = np.arange(h, dtype=np.float32)[:, None]
    xs = np.arange(w, dtype=np.float32)[None, :]
    b = float(max(3, min(bevel, min(h, w) // 3)))

    dy = np.zeros((h, 1), dtype=np.float32)
    dx = np.zeros((1, w), dtype=np.float32)
    mt = ys < b
    dy[mt] -= strength * ((1.0 - ys[mt] / b) ** 2)
    mb = (h - 1.0 - ys) < b
    dy[mb] += strength * ((1.0 - (h - 1.0 - ys[mb]) / b) ** 2)
    ml = xs < b
    dx[ml] -= strength * ((1.0 - xs[ml] / b) ** 2)
    mr = (w - 1.0 - xs) < b
    dx[mr] += strength * ((1.0 - (w - 1.0 - xs[mr]) / b) ** 2)

    sy = np.clip(np.round(ys + dy).astype(np.int32), 0, h - 1)
    sx = np.clip(np.round(xs + dx).astype(np.int32), 0, w - 1)
    return img_arr[sy, sx]


class FloatingGlass(QFrame):
    """Floating Liquid Glass surface with live under-glass content blur, edge lens & specular rim."""

    def __init__(
        self,
        tokens: ThemeTokens,
        *,
        role: str = "bar",  # "bar", "inspector", "popover", "dialog"
        radius: int = 24,
        pill: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self._role = role
        self._radius = radius
        self._pill = pill
        self._backdrop_source: QWidget | None = None
        self._is_sampling = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.update()

    def set_backdrop_source(self, widget: QWidget | None) -> None:
        """Bind the underlying scrolling content widget whose pixels pass beneath this glass."""
        self._backdrop_source = widget
        self.update()

    def _capture_live_underlay(self) -> QPixmap | None:
        src = self._backdrop_source
        if src is None or not src.isVisible() or self._is_sampling or self._tokens.solid:
            return None
        w, h = self.width(), self.height()
        if w < 16 or h < 12:
            return None
        top_left = self.mapTo(src, QPoint(0, 0))
        region = QRect(top_left.x(), top_left.y(), w, h).intersected(src.rect())
        if region.width() < 12 or region.height() < 8:
            return None

        self._is_sampling = True
        try:
            grabbed = src.grab(region)
        finally:
            self._is_sampling = False
        if grabbed.isNull():
            return None

        sw = max(24, region.width() // 3)
        sh = max(12, region.height() // 3)
        small = grabbed.toImage().convertToFormat(QImage.Format.Format_RGBA8888).scaled(
            sw,
            sh,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        arr = np.frombuffer(small.bits(), dtype=np.uint8).reshape((sh, sw, 4)).copy()
        warped = _edge_refract_rgba(arr, bevel=7, strength=3.0)
        blurred = _box_blur_rgba(warped, radius=5, passes=3)
        saturated = _saturate_rgba(blurred, factor=1.70)
        out_img = QImage(saturated.data, sw, sh, sw * 4, QImage.Format.Format_RGBA8888).copy()
        return QPixmap.fromImage(out_img).scaled(
            region.width(),
            region.height(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        if rect.width() <= 4 or rect.height() <= 4:
            return

        r = rect.height() / 2.0 if self._pill else min(float(self._radius), rect.height() / 2.0)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 1. Soft ambient elevation shadow
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(rect.adjusted(-0.5, 0.8, 0.5, 1.4), r + 0.5, r + 0.5)
        sh_col = parse_qcolor(self._tokens.shadow_col)
        sh_col.setAlpha(min(sh_col.alpha(), 55 if self._tokens.mode == "light" else 95))
        p.setPen(QPen(sh_col, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shadow_path)

        path = QPainterPath()
        path.addRoundedRect(rect, r, r)

        # 2. Live blurred + saturated + edge-refracted content passing behind this glass
        p.save()
        p.setClipPath(path)
        underlay = self._capture_live_underlay()
        if underlay is not None:
            p.drawPixmap(0, 0, underlay)

        # 3. Calibrated glass tint (controlled by macOS 27 Clear -> Tinted slider)
        p.fillPath(path, self._tokens.glass_fill_qcolor(role=self._role))
        p.restore()

        # 4. Crisp 0.75px hairline perimeter + bright top inset specular highlight
        p.setPen(QPen(parse_qcolor(self._tokens.line), 0.9))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        inner = rect.adjusted(0.8, 0.8, -0.8, -0.8)
        inner_path = QPainterPath()
        inner_path.addRoundedRect(inner, max(2.0, r - 0.8), max(2.0, r - 0.8))
        rim_grad = QLinearGradient(inner.topLeft(), inner.bottomLeft())
        rim_grad.setColorAt(0.0, parse_qcolor(self._tokens.spec_top))
        rim_grad.setColorAt(0.35, parse_qcolor(self._tokens.spec_edge))
        rim_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(QPen(rim_grad, 1.0))
        p.drawPath(inner_path)

        p.end()


class TopScrollFade(QWidget):
    """Subtle top scroll-edge gradient softening thumbnails right as they pass under the toolbar."""

    def __init__(self, tokens: ThemeTokens, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self._fade_enabled = True
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.update()

    def set_fade_enabled(self, enabled: bool) -> None:
        self._fade_enabled = bool(enabled)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._fade_enabled:
            return
        p = QPainter(self)
        base = QColor(self._tokens.canvas)
        grad = QLinearGradient(0, 0, 0, self.height())
        c0 = QColor(base)
        c0.setAlphaF(0.75)
        c1 = QColor(base)
        c1.setAlphaF(0.0)
        grad.setColorAt(0.0, c0)
        grad.setColorAt(0.15, c0)
        grad.setColorAt(1.0, c1)
        p.fillRect(self.rect(), grad)
        p.end()
