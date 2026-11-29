"""Authentic Monochrome Desktop Liquid Glass primitives with real backdrop blur & specular rims."""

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


def _fast_box_blur_rgba(img_arr: np.ndarray, radius: int = 8, passes: int = 3) -> np.ndarray:
    """Pure-NumPy O(N) separable 3-pass box blur approximating smooth Gaussian blur."""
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


class AuroraCanvas(QWidget):
    """Subtle monochrome architectural studio canvas caching a blurred refraction map."""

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
    """Squarish desktop frosted glass panel with real backdrop blur & neutral white specular rim.

    Optionally accepts a live `refraction_source` widget (such as a scrolling thumbnail
    viewport that extends behind the glass bar) so scrolled PDF pages visibly refract and
    softly glow through the frosted glass surface.
    """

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
        self._refraction_source: QWidget | None = None
        self._is_sampling_refraction = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self.update()

    def set_refraction_source(self, source: QWidget | None) -> None:
        """Bind a sibling scrollable widget whose pixels should live-blur through this glass."""
        self._refraction_source = source
        self.update()

    def _find_aurora_canvas(self) -> AuroraCanvas | None:
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, AuroraCanvas):
                return widget
            widget = widget.parentWidget()
        return None

    def _sample_blurred_live_source(self) -> QPixmap | None:
        src = self._refraction_source
        if src is None or not src.isVisible() or self._is_sampling_refraction:
            return None
        w, h = self.width(), self.height()
        if w < 16 or h < 12:
            return None
        # Compute intersection of this glass bar mapped into source coordinates
        top_left = self.mapTo(src, QPoint(0, 0))
        region = QRect(top_left.x(), top_left.y(), w, h).intersected(src.rect())
        if region.width() < 16 or region.height() < 8:
            return None

        self._is_sampling_refraction = True
        try:
            grabbed = src.grab(region)
        finally:
            self._is_sampling_refraction = False

        if grabbed.isNull():
            return None

        # Downscale 3x -> 3-pass separable blur -> smooth upscale (fast ~1.5ms real optical blur!)
        sw = max(24, region.width() // 3)
        sh = max(12, region.height() // 3)
        small = grabbed.toImage().convertToFormat(QImage.Format.Format_RGBA8888).scaled(
            sw,
            sh,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        ptr = small.bits()
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((sh, sw, 4)).copy()
        blurred = _fast_box_blur_rgba(arr, radius=6, passes=3)
        out_img = QImage(
            blurred.data,
            sw,
            sh,
            sw * 4,
            QImage.Format.Format_RGBA8888,
        ).copy()
        return QPixmap.fromImage(out_img).scaled(
            region.width(),
            region.height(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        rect = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
        if rect.width() <= 2 or rect.height() <= 2:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        painter.save()
        painter.setClipPath(path)

        # 1. Base blurred backdrop from AuroraCanvas
        aurora = self._find_aurora_canvas()
        if aurora is not None:
            backdrop = aurora.blurred_backdrop()
            if backdrop is not None:
                origin = self.mapTo(aurora, QPoint(0, 0))
                src_rect = QRect(origin.x(), origin.y(), self.width(), self.height())
                painter.drawPixmap(self.rect(), backdrop, src_rect)

        # 2. Live blurred refraction of scrolled content passing behind this glass bar
        live_blur = self._sample_blurred_live_source()
        if live_blur is not None:
            painter.setOpacity(0.55 if self._palette.mode == "light" else 0.45)
            painter.drawPixmap(0, 0, live_blur)
            painter.setOpacity(1.0)

        # 3. Calibrated neutral translucent frost fill (pure white on Light, smoked obsidian on Dark)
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

        # Subtle overhead specular liquid sheen
        sheen_h = min(22.0, rect.height() * 0.28)
        sheen = QLinearGradient(rect.topLeft(), QPoint(int(rect.left()), int(rect.top() + sheen_h)))
        sheen.setColorAt(0.0, QColor(255, 255, 255, 52 if self._palette.mode == "light" else 18))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillPath(path, sheen)
        painter.restore()

        # 4. Crisp 1px neutral specular rim stroke
        rim = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        rim.setColorAt(0.0, QColor(self._palette.rim_top))
        rim.setColorAt(0.50, QColor(self._palette.rim_mid))
        rim.setColorAt(1.0, QColor(self._palette.rim_bottom))
        painter.setPen(QPen(rim, 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        painter.end()


class ScrollEdgeFade(QWidget):
    """Non-interactive progressive edge fade softening scrolled thumbnails near floating glass."""

    def __init__(
        self,
        palette: GlassPalette,
        *,
        edge: str = "top",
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
            c0.setAlphaF(0.72)
            c1 = QColor(base)
            c1.setAlphaF(0.28)
            c2 = QColor(base)
            c2.setAlphaF(0.0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
        else:
            c0 = QColor(base)
            c0.setAlphaF(0.0)
            c1 = QColor(base)
            c1.setAlphaF(0.30)
            c2 = QColor(base)
            c2.setAlphaF(0.74)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
        painter.fillRect(self.rect(), grad)
        painter.end()
