"""Real Optical Liquid Glass engine for Qt 6: Textured Backdrop + Edge-Bevel Lens Refraction + Blur/Saturate + Dual Specular Rims."""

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

from pdf_separator.gui.theme import GlassPalette, parse_qcolor


def _fast_box_blur_rgba(img_arr: np.ndarray, radius: int = 5, passes: int = 3) -> np.ndarray:
    """Pure-NumPy O(N) separable 3-pass box blur (~14-18px Gaussian optical blur)."""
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


def _boost_saturation_rgba(img_arr: np.ndarray, factor: float = 1.60) -> np.ndarray:
    """Apply optical saturate(160%) so refracted glass stays luminous instead of muddy."""
    arr = img_arr.astype(np.float32)
    rgb = arr[:, :, :3]
    luma = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2])[:, :, None]
    boosted = np.clip(luma + factor * (rgb - luma), 0.0, 255.0)
    out = arr.copy()
    out[:, :, :3] = boosted
    return out.astype(np.uint8)


def _apply_edge_lens_refraction(img_arr: np.ndarray, bevel_px: int = 10, strength: float = 4.2) -> np.ndarray:
    """Bend pixels along the outer glass bevel to simulate Apple Liquid Glass lens refraction."""
    h, w, _ = img_arr.shape
    if h < 12 or w < 12:
        return img_arr

    ys = np.arange(h, dtype=np.float32)[:, None]
    xs = np.arange(w, dtype=np.float32)[None, :]

    dist_top = ys
    dist_bot = (h - 1.0) - ys
    dist_left = xs
    dist_right = (w - 1.0) - xs

    # Smooth quadratic lens bending near all four bevel edges
    b = float(max(4, min(bevel_px, min(h, w) // 3)))
    dy = np.zeros((h, 1), dtype=np.float32)
    dx = np.zeros((1, w), dtype=np.float32)

    m_top = dist_top < b
    dy[m_top] -= strength * ((1.0 - dist_top[m_top] / b) ** 2)
    m_bot = dist_bot < b
    dy[m_bot] += strength * ((1.0 - dist_bot[m_bot] / b) ** 2)

    m_left = dist_left < b
    dx[m_left] -= strength * ((1.0 - dist_left[m_left] / b) ** 2)
    m_right = dist_right < b
    dx[m_right] += strength * ((1.0 - dist_right[m_right] / b) ** 2)

    src_y = np.clip(np.round(ys + dy).astype(np.int32), 0, h - 1)
    src_x = np.clip(np.round(xs + dx).astype(np.int32), 0, w - 1)
    return img_arr[src_y, src_x]


class AuroraCanvas(QWidget):
    """Textured monochrome fluid-wave + architectural micro-grid backdrop for visible glass refraction.

    Glass over flat black or flat white reads as a dead gray box; subtle organic light waves
    plus a crisp micro-weave give every Liquid Glass panel real texture to blur and refract.
    """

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

    def sharp_backdrop(self) -> QPixmap | None:
        if self._sharp_pixmap is None or self._cached_size != (self.width(), self.height()):
            self._rebuild_backdrops()
        return self._sharp_pixmap

    def blurred_backdrop(self) -> QPixmap | None:
        if self._blurred_pixmap is None or self._cached_size != (self.width(), self.height()):
            self._rebuild_backdrops()
        return self._blurred_pixmap

    def _rebuild_backdrops(self) -> None:
        w = max(self.width(), 64)
        h = max(self.height(), 64)
        self._cached_size = (w, h)

        # Generate fluid silk-wave + architectural micro-weave texture at 1/2 resolution (crisp & fast!)
        sw = max(240, w // 2)
        sh = max(160, h // 2)
        y = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
        x = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]

        # Organic multi-harmonic liquid waves (inspired by monochrome ocean/smoke ripples)
        wave1 = np.sin(x * 5.2 + y * 3.1 + 0.7 * np.sin(y * 4.4 - x * 2.2))
        wave2 = np.cos(x * 2.8 - y * 4.6 + 0.6 * np.cos(x * 3.5 + y * 2.4))
        ridge = 0.5 + 0.30 * wave1 + 0.20 * wave2  # ~0.0 .. 1.0

        # Subtle architectural micro-dot/woven grid (gives bevel refraction visible optical geometry!)
        gx = (np.arange(sw, dtype=np.int32) % 6 == 0)[None, :]
        gy = (np.arange(sh, dtype=np.int32) % 6 == 0)[:, None]
        micro_grid = (gx | gy).astype(np.float32) * 0.5 + (gx & gy).astype(np.float32) * 0.5

        if self._palette.mode == "dark":
            # Deep obsidian silk waves (#0A0A0C .. #2F2F36) + subtle silver micro-weave
            lum = 10.0 + ridge * 38.0 + micro_grid * 13.0
            # Gentle diagonal soft spotlight so dark glass catches bright upper-left light
            spot = np.exp(-(((x - 0.22) ** 2) / 0.16 + ((y - 0.18) ** 2) / 0.18)) * 26.0
            spot2 = np.exp(-(((x - 0.80) ** 2) / 0.20 + ((y - 0.78) ** 2) / 0.22)) * 18.0
            val = np.clip(lum + spot + spot2, 8.0, 88.0)
            r = np.clip(val * 0.99, 0, 255)
            g = np.clip(val * 1.00, 0, 255)
            b = np.clip(val * 1.03, 0, 255)
        else:
            # Sunlit alabaster pearl waves (#C4C6CE .. #F7F8FA) + subtle cool architectural weave
            lum = 198.0 + ridge * 46.0 - micro_grid * 10.0
            spot = np.exp(-(((x - 0.20) ** 2) / 0.18 + ((y - 0.16) ** 2) / 0.20)) * 18.0
            val = np.clip(lum + spot, 184.0, 252.0)
            r = np.clip(val * 0.995, 0, 255)
            g = np.clip(val * 1.000, 0, 255)
            b = np.clip(val * 1.008, 0, 255)

        rgba = np.empty((sh, sw, 4), dtype=np.uint8)
        rgba[:, :, 0] = r.astype(np.uint8)
        rgba[:, :, 1] = g.astype(np.uint8)
        rgba[:, :, 2] = b.astype(np.uint8)
        rgba[:, :, 3] = 255

        sharp_img = QImage(rgba.data, sw, sh, sw * 4, QImage.Format.Format_RGBA8888).copy()
        self._sharp_pixmap = QPixmap.fromImage(sharp_img).scaled(
            w,
            h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        # Precompute blur(14px) + saturate(160%) backdrop map for fast glass sampling
        blurred = _fast_box_blur_rgba(rgba, radius=5, passes=3)
        blurred = _boost_saturation_rgba(blurred, factor=1.60)
        blur_img = QImage(blurred.data, sw, sh, sw * 4, QImage.Format.Format_RGBA8888).copy()
        self._blurred_pixmap = QPixmap.fromImage(blur_img).scaled(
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
    """Squarish desktop Liquid Glass panel with edge lens refraction, low-tint frost & dual specular rims."""

    def __init__(
        self,
        palette: GlassPalette,
        *,
        role: str = "panel",  # "chrome", "panel", "card"
        radius: int = 9,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._role = role
        self._radius = radius
        self._refracted_cache: QPixmap | None = None
        self._cache_key: tuple[int, int, int, int, str, bool] | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self._refracted_cache = None
        self._cache_key = None
        self.update()

    def _find_aurora_canvas(self) -> AuroraCanvas | None:
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, AuroraCanvas):
                return widget
            widget = widget.parentWidget()
        return None

    def _get_refracted_backdrop(self, aurora: AuroraCanvas) -> QPixmap | None:
        origin = self.mapTo(aurora, QPoint(0, 0))
        w, h = self.width(), self.height()
        key = (origin.x(), origin.y(), w, h, self._palette.mode, self._palette.solid)
        if self._refracted_cache is not None and self._cache_key == key:
            return self._refracted_cache

        src_pix = aurora.blurred_backdrop()
        if src_pix is None or w < 8 or h < 8:
            return None

        src_rect = QRect(origin.x(), origin.y(), w, h).intersected(src_pix.rect())
        if src_rect.width() < 8 or src_rect.height() < 8:
            return None

        crop = src_pix.copy(src_rect)
        # Apply genuine curved edge-bevel lens refraction at 1/2 scale (blazing fast & cached!)
        sw = max(24, crop.width() // 2)
        sh = max(16, crop.height() // 2)
        small = crop.toImage().convertToFormat(QImage.Format.Format_RGBA8888).scaled(
            sw,
            sh,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        ptr = small.bits()
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((sh, sw, 4)).copy()
        warped = _apply_edge_lens_refraction(arr, bevel_px=9, strength=4.5)
        out_img = QImage(warped.data, sw, sh, sw * 4, QImage.Format.Format_RGBA8888).copy()
        self._refracted_cache = QPixmap.fromImage(out_img).scaled(
            w,
            h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._cache_key = key
        return self._refracted_cache

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        self._refracted_cache = None

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refracted_cache = None

    def paintEvent(self, event) -> None:  # noqa: N802
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        if rect.width() <= 4 or rect.height() <= 4:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 1. Soft outer ambient shadow (subtle thin-glass depth)
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(rect.adjusted(-0.5, 0.5, 0.5, 1.0), self._radius + 0.5, self._radius + 0.5)
        shadow_col = QColor(0, 0, 0, 26 if self._palette.mode == "light" else 72)
        painter.setPen(QPen(shadow_col, 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(shadow_path)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        painter.save()
        painter.setClipPath(path)

        # 2. Blurred + Saturated(160%) + Edge-Lens-Refracted backdrop (skipped in Solid fallback)
        if not self._palette.solid:
            aurora = self._find_aurora_canvas()
            if aurora is not None:
                refracted = self._get_refracted_backdrop(aurora)
                if refracted is not None:
                    painter.drawPixmap(self.rect(), refracted)

        # 3. Low-tint translucent Liquid Glass fill (18-26% Light / 32-38% Dark)
        if self._role == "chrome":
            tint = parse_qcolor(self._palette.chrome_tint)
        elif self._role == "card":
            tint = parse_qcolor(self._palette.card_tint)
        else:
            tint = parse_qcolor(self._palette.panel_tint)
        painter.fillPath(path, tint)

        # Subtle liquid internal reflection along top edge
        if not self._palette.solid:
            sheen_h = min(20.0, rect.height() * 0.26)
            sheen = QLinearGradient(rect.topLeft(), QPoint(int(rect.left()), int(rect.top() + sheen_h)))
            sheen.setColorAt(0.0, QColor(255, 255, 255, 42 if self._palette.mode == "light" else 16))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillPath(path, sheen)
        painter.restore()

        # 4. Inset Highlight #1: Full 1px --glass-edge perimeter ring
        painter.setPen(QPen(parse_qcolor(self._palette.glass_edge), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # 5. Inset Highlight #2: Directional --glass-specular bevel catchlight (top-left + soft bottom-right bounce)
        inner_rect = rect.adjusted(0.8, 0.8, -0.8, -0.8)
        inner_path = QPainterPath()
        inner_path.addRoundedRect(inner_rect, max(2.0, self._radius - 0.8), max(2.0, self._radius - 0.8))

        spec_grad = QLinearGradient(inner_rect.topLeft(), inner_rect.bottomRight())
        spec_top = parse_qcolor(self._palette.glass_specular)
        spec_zero = QColor(255, 255, 255, 0)
        spec_bot = parse_qcolor(self._palette.glass_specular_bounce)
        spec_grad.setColorAt(0.0, spec_top)
        spec_grad.setColorAt(0.26, spec_zero)
        spec_grad.setColorAt(0.74, spec_zero)
        spec_grad.setColorAt(1.0, spec_bot)

        painter.setPen(QPen(spec_grad, 1.15))
        painter.drawPath(inner_path)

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
            c0.setAlphaF(0.68)
            c1 = QColor(base)
            c1.setAlphaF(0.24)
            c2 = QColor(base)
            c2.setAlphaF(0.0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
        else:
            c0 = QColor(base)
            c0.setAlphaF(0.0)
            c1 = QColor(base)
            c1.setAlphaF(0.26)
            c2 = QColor(base)
            c2.setAlphaF(0.70)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
        painter.fillRect(self.rect(), grad)
        painter.end()
