"""Real Optical Liquid Glass engine: Live Windows 11 DWM Acrylic + Fallback Textured Lens Refraction."""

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
    """Root backdrop supporting live Windows 11 see-through DWM Acrylic OR textured monochrome fallback.

    - When `native_acrylic` is True (and not in Solid accessibility mode), clears the client
      area to pure transparent alpha=0 so Windows 11's live GPU-blurred Acrylic desktop shines
      directly through the window and every frosted GlassPanel.
    - On non-Windows-11 platforms or headless CI, paints a textured monochrome fluid-wave +
      architectural micro-grid canvas with real NumPy edge-bevel lens refraction.
    """

    def __init__(
        self,
        palette: GlassPalette,
        *,
        native_acrylic: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._native_acrylic = native_acrylic
        self._sharp_pixmap: QPixmap | None = None
        self._blurred_pixmap: QPixmap | None = None
        self._cached_size = (0, 0)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    @property
    def palette_tokens(self) -> GlassPalette:
        return self._palette

    @property
    def native_acrylic_active(self) -> bool:
        return self._native_acrylic and not self._palette.solid

    def set_native_acrylic(self, active: bool) -> None:
        self._native_acrylic = active
        self.update()

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self._cached_size = (0, 0)
        if not self.native_acrylic_active:
            self._rebuild_backdrops()
        self.update()

    def blurred_backdrop(self) -> QPixmap | None:
        if self.native_acrylic_active:
            return None
        if self._blurred_pixmap is None or self._cached_size != (self.width(), self.height()):
            self._rebuild_backdrops()
        return self._blurred_pixmap

    def _rebuild_backdrops(self) -> None:
        w = max(self.width(), 64)
        h = max(self.height(), 64)
        self._cached_size = (w, h)

        sw = max(240, w // 2)
        sh = max(160, h // 2)
        y = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
        x = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]

        wave1 = np.sin(x * 5.2 + y * 3.1 + 0.7 * np.sin(y * 4.4 - x * 2.2))
        wave2 = np.cos(x * 2.8 - y * 4.6 + 0.6 * np.cos(x * 3.5 + y * 2.4))
        ridge = 0.5 + 0.30 * wave1 + 0.20 * wave2

        gx = (np.arange(sw, dtype=np.int32) % 6 == 0)[None, :]
        gy = (np.arange(sh, dtype=np.int32) % 6 == 0)[:, None]
        micro_grid = (gx | gy).astype(np.float32) * 0.5 + (gx & gy).astype(np.float32) * 0.5

        if self._palette.mode == "dark":
            lum = 10.0 + ridge * 38.0 + micro_grid * 13.0
            spot = np.exp(-(((x - 0.22) ** 2) / 0.16 + ((y - 0.18) ** 2) / 0.18)) * 26.0
            spot2 = np.exp(-(((x - 0.80) ** 2) / 0.20 + ((y - 0.78) ** 2) / 0.22)) * 18.0
            val = np.clip(lum + spot + spot2, 8.0, 88.0)
            r = np.clip(val * 0.99, 0, 255)
            g = np.clip(val * 1.00, 0, 255)
            b = np.clip(val * 1.03, 0, 255)
        else:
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
        if not self.native_acrylic_active:
            self._rebuild_backdrops()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        if self.native_acrylic_active:
            # Clear to pure transparent alpha=0 (or ultra-light veil) so Windows 11 live GPU
            # Acrylic blur of the real desktop & open apps shines right through!
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            veil = QColor(255, 255, 255, 16) if self._palette.mode == "light" else QColor(10, 10, 14, 24)
            painter.fillRect(self.rect(), veil)
            painter.end()
            return

        if self._palette.solid:
            painter.fillRect(self.rect(), QColor("#ECECF0" if self._palette.mode == "light" else "#101013"))
            painter.end()
            return

        if self._sharp_pixmap is None or self._cached_size != (self.width(), self.height()):
            self._rebuild_backdrops()
        if self._sharp_pixmap is not None:
            painter.drawPixmap(0, 0, self._sharp_pixmap)
        painter.end()


class GlassPanel(QFrame):
    """Squarish desktop Liquid Glass panel with real see-through tint & dual specular rims."""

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
        if aurora.native_acrylic_active:
            return None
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
        shadow_col = QColor(0, 0, 0, 24 if self._palette.mode == "light" else 68)
        painter.setPen(QPen(shadow_col, 1.3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(shadow_path)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        painter.save()
        painter.setClipPath(path)

        # 2. Fallback textured lens refraction when NOT using live OS Desktop Acrylic
        aurora = self._find_aurora_canvas()
        if not self._palette.solid and aurora is not None and not aurora.native_acrylic_active:
            refracted = self._get_refracted_backdrop(aurora)
            if refracted is not None:
                painter.drawPixmap(self.rect(), refracted)

        # 3. Low-tint translucent Liquid Glass fill (lets live DWM Acrylic desktop glow right through!)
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
            sheen.setColorAt(0.0, QColor(255, 255, 255, 42 if self._palette.mode == "light" else 18))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.fillPath(path, sheen)
        painter.restore()

        # 4. Inset Highlight #1: Full 1px --glass-edge perimeter ring
        painter.setPen(QPen(parse_qcolor(self._palette.glass_edge), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # 5. Inset Highlight #2: Directional --glass-specular bevel catchlight
        inner_rect = rect.adjusted(0.8, 0.8, -0.8, -0.8)
        inner_path = QPainterPath()
        inner_path.addRoundedRect(inner_rect, max(2.0, self._radius - 0.8), max(2.0, self._radius - 0.8))

        spec_grad = QLinearGradient(inner_rect.topLeft(), inner_rect.bottomRight())
        spec_top = parse_qcolor(self._palette.glass_specular)
        spec_zero = QColor(255, 255, 255, 0)
        spec_bot = parse_qcolor(self._palette.glass_specular_bounce)
        spec_grad.setColorAt(0.0, spec_top)
        spec_grad.setColorAt(0.28, spec_zero)
        spec_grad.setColorAt(0.72, spec_zero)
        spec_grad.setColorAt(1.0, spec_bot)

        painter.setPen(QPen(spec_grad, 1.15))
        painter.drawPath(inner_path)

        painter.end()


class ScrollEdgeFade(QWidget):
    """Non-interactive progressive edge fade (disabled automatically over transparent OS Acrylic)."""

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
        self._enabled_fade = True
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self.update()

    def set_fade_enabled(self, enabled: bool) -> None:
        self._enabled_fade = enabled
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._enabled_fade:
            return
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
