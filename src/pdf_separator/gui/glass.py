"""Authentic Desktop Liquid Glass primitives: AuroraCanvas, GlassPanel, and ScrollEdgeFade."""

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
    QRadialGradient,
)
from PySide6.QtWidgets import QFrame, QWidget

from pdf_separator.gui.theme import GlassPalette


def _fast_box_blur_rgba(img_arr: np.ndarray, radius: int = 7, passes: int = 3) -> np.ndarray:
    """Pure-NumPy O(N) separable 3-pass box blur (approximates smooth Gaussian blur)."""
    arr = img_arr.astype(np.float32)
    h, w, _ = arr.shape
    k = 2 * radius + 1
    if h < k or w < k:
        return img_arr
    for _ in range(passes):
        # Horizontal pass
        padded = np.pad(arr, ((0, 0), (radius, radius), (0, 0)), mode="edge")
        csum = np.cumsum(padded, axis=1)
        csum = np.concatenate([np.zeros((h, 1, 4), dtype=np.float32), csum], axis=1)
        arr = (csum[:, k:, :] - csum[:, :-k, :]) / k
        # Vertical pass
        padded = np.pad(arr, ((radius, radius), (0, 0), (0, 0)), mode="edge")
        csum = np.cumsum(padded, axis=0)
        csum = np.concatenate([np.zeros((1, w, 4), dtype=np.float32), csum], axis=0)
        arr = (csum[k:, :, :] - csum[:-k, :, :]) / k
    return np.clip(arr, 0, 255).astype(np.uint8)


class AuroraCanvas(QWidget):
    """Root backdrop painting a soft 4-orb chromatic mesh and caching a blurred refraction map."""

    def __init__(self, palette: GlassPalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._sharp_pixmap: QPixmap | None = None
        self._blurred_pixmap: QPixmap | None = None
        self._cached_size = (0, 0)

    @property
    def palette_tokens(self) -> GlassPalette:
        return self._palette

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self._cached_size = (0, 0)
        self._rebuild_backdrops()
        self.update()

    def blurred_backdrop(self) -> QPixmap | None:
        if self._blurred_pixmap is None or self._cached_size != (self.width(), self.height()):
            self._rebuild_backdrops()
        return self._blurred_pixmap

    def _rebuild_backdrops(self) -> None:
        w = max(self.width(), 64)
        h = max(self.height(), 64)
        self._cached_size = (w, h)

        # Render at 1/4 scale for silky-smooth aurora gradients & fast 28px-equivalent blur
        sw = max(160, w // 4)
        sh = max(120, h // 4)
        img = QImage(sw, sh, QImage.Format.Format_RGBA8888)
        img.fill(QColor(self._palette.canvas_base))

        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        diag = max(sw, sh)
        for hex_col, alpha, cx, cy, rad in self._palette.orb_colors:
            center = QPoint(int(cx * sw), int(cy * sh))
            r = rad * diag
            grad = QRadialGradient(center, r)
            c0 = QColor(hex_col)
            c0.setAlphaF(alpha)
            c1 = QColor(hex_col)
            c1.setAlphaF(alpha * 0.42)
            c2 = QColor(hex_col)
            c2.setAlphaF(0.0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.45, c1)
            grad.setColorAt(1.0, c2)
            painter.fillRect(0, 0, sw, sh, grad)
        painter.end()

        self._sharp_pixmap = QPixmap.fromImage(img).scaled(
            w,
            h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        # Compute real blurred refraction buffer via 3-pass separable box blur
        ptr = img.bits()
        buf = np.frombuffer(ptr, dtype=np.uint8).reshape((sh, sw, 4)).copy()
        blurred_arr = _fast_box_blur_rgba(buf, radius=8, passes=3)
        blurred_img = QImage(
            blurred_arr.data,
            sw,
            sh,
            sw * 4,
            QImage.Format.Format_RGBA8888,
        ).copy()
        self._blurred_pixmap = QPixmap.fromImage(blurred_img).scaled(
            w,
            h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rebuild_backdrops()

    def paintEvent(self, event) -> None:  # noqa: N802
        if self._sharp_pixmap is None or self._cached_size != (self.width(), self.height()):
            self._rebuild_backdrops()
        painter = QPainter(self)
        if self._sharp_pixmap is not None:
            painter.drawPixmap(0, 0, self._sharp_pixmap)
        painter.end()


class GlassPanel(QFrame):
    """Squarish desktop frosted glass panel with real backdrop blur & white specular rim."""

    def __init__(
        self,
        palette: GlassPalette,
        *,
        role: str = "panel",  # "chrome", "panel", "card"
        radius: int = 8,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._role = role
        self._radius = radius
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self.update()

    def _find_aurora_canvas(self) -> AuroraCanvas | None:
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, AuroraCanvas):
                return widget
            widget = widget.parentWidget()
        return None

    def paintEvent(self, event) -> None:  # noqa: N802
        rect = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
        if rect.width() <= 2 or rect.height() <= 2:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        # 1. Clip & paint real blurred aurora backdrop aligned to global window coordinates
        painter.save()
        painter.setClipPath(path)
        aurora = self._find_aurora_canvas()
        if aurora is not None:
            backdrop = aurora.blurred_backdrop()
            if backdrop is not None:
                origin = self.mapTo(aurora, QPoint(0, 0))
                src = QRect(origin.x(), origin.y(), self.width(), self.height())
                painter.drawPixmap(self.rect(), backdrop, src)

        # 2. Translucent vertical frost gradient (calibrated 48-68% density)
        if self._role == "chrome":
            top_c = QColor(self._palette.chrome_top)
            bot_c = QColor(self._palette.chrome_bottom)
        elif self._role == "card":
            top_c = QColor(self._palette.card_top)
            bot_c = QColor(self._palette.card_bottom)
        else:
            top_c = QColor(self._palette.panel_top)
            bot_c = QColor(self._palette.panel_bottom)

        frost = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        frost.setColorAt(0.0, top_c)
        frost.setColorAt(1.0, bot_c)
        painter.fillPath(path, frost)

        # Subtle top inner gloss sheen (soft overhead reflection)
        sheen = QLinearGradient(rect.topLeft(), QPoint(int(rect.left()), int(rect.top() + min(28, rect.height() * 0.3))))
        sheen_top = QColor(255, 255, 255, 42 if self._palette.mode == "light" else 16)
        sheen_end = QColor(255, 255, 255, 0)
        sheen.setColorAt(0.0, sheen_top)
        sheen.setColorAt(1.0, sheen_end)
        painter.fillPath(path, sheen)
        painter.restore()

        # 3. Neutral white vertical specular rim stroke (zero saturated colored border)
        rim = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        rim.setColorAt(0.0, QColor(self._palette.rim_top))
        rim.setColorAt(0.48, QColor(self._palette.rim_mid))
        rim.setColorAt(1.0, QColor(self._palette.rim_bottom))
        pen = QPen(rim, 1.2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        painter.end()


class ScrollEdgeFade(QWidget):
    """Non-interactive progressive edge fade softening scrolled thumbnails under floating chrome."""

    def __init__(
        self,
        palette: GlassPalette,
        *,
        edge: str = "top",  # "top" or "bottom"
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._edge = edge
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        base = QColor(self._palette.canvas_base)
        grad = QLinearGradient(0, 0, 0, self.height())
        if self._edge == "top":
            c0 = QColor(base)
            c0.setAlphaF(0.76)
            c1 = QColor(base)
            c1.setAlphaF(0.32)
            c2 = QColor(base)
            c2.setAlphaF(0.0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
        else:
            c0 = QColor(base)
            c0.setAlphaF(0.0)
            c1 = QColor(base)
            c1.setAlphaF(0.36)
            c2 = QColor(base)
            c2.setAlphaF(0.78)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
        painter.fillRect(self.rect(), grad)
        painter.end()
