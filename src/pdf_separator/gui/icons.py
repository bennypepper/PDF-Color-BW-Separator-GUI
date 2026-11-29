"""Crisp HiDPI programmatic vector icons & custom application icon generator."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)


def create_app_icon_pixmap(size: int = 256) -> QPixmap:
    """Render the custom squarish Liquid Glass split Color/B&W page app icon."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    s = float(size)
    margin = s * 0.06
    bg_rect = QRectF(margin, margin, s - 2 * margin, s - 2 * margin)
    radius = s * 0.18

    # Deep slate-cobalt base plate
    bg_grad = QLinearGradient(bg_rect.topLeft(), bg_rect.bottomRight())
    bg_grad.setColorAt(0.0, QColor("#0F172A"))
    bg_grad.setColorAt(0.55, QColor("#1E3A8A"))
    bg_grad.setColorAt(1.0, QColor("#1E293B"))
    bg_path = QPainterPath()
    bg_path.addRoundedRect(bg_rect, radius, radius)
    p.fillPath(bg_path, bg_grad)

    # Outer white specular rim
    rim_grad = QLinearGradient(bg_rect.topLeft(), bg_rect.bottomLeft())
    rim_grad.setColorAt(0.0, QColor(255, 255, 255, 165))
    rim_grad.setColorAt(0.5, QColor(255, 255, 255, 45))
    rim_grad.setColorAt(1.0, QColor(255, 255, 255, 95))
    p.setPen(QPen(rim_grad, max(1.5, s * 0.015)))
    p.drawPath(bg_path)

    # Left sheet: Monochrome / B&W page
    left_rect = QRectF(s * 0.19, s * 0.24, s * 0.34, s * 0.50)
    left_path = QPainterPath()
    left_path.addRoundedRect(left_rect, s * 0.045, s * 0.045)
    bw_grad = QLinearGradient(left_rect.topLeft(), left_rect.bottomRight())
    bw_grad.setColorAt(0.0, QColor("#F8FAFC"))
    bw_grad.setColorAt(1.0, QColor("#CBD5E1"))
    p.fillPath(left_path, bw_grad)
    p.setPen(QPen(QColor("#334155"), max(1.2, s * 0.012)))
    p.drawPath(left_path)

    # Subtle grayscale text lines on left sheet
    p.setPen(QPen(QColor("#475569"), max(1.5, s * 0.022), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for i, frac in enumerate((0.36, 0.45, 0.54, 0.63)):
        line_w = s * (0.20 if i != 3 else 0.13)
        p.drawLine(QPointF(s * 0.25, s * frac), QPointF(s * 0.25 + line_w, s * frac))

    # Right overlapping sheet: Vivid prism color frosted card
    right_rect = QRectF(s * 0.47, s * 0.28, s * 0.34, s * 0.50)
    right_path = QPainterPath()
    right_path.addRoundedRect(right_rect, s * 0.045, s * 0.045)
    col_grad = QLinearGradient(right_rect.topLeft(), right_rect.bottomRight())
    col_grad.setColorAt(0.0, QColor("#38BDF8"))
    col_grad.setColorAt(0.48, QColor("#818CF8"))
    col_grad.setColorAt(1.0, QColor("#F43F5E"))
    p.fillPath(right_path, col_grad)

    # Frosted top gloss on color card
    gloss = QLinearGradient(right_rect.topLeft(), QPointF(right_rect.left(), right_rect.top() + right_rect.height() * 0.55))
    gloss.setColorAt(0.0, QColor(255, 255, 255, 110))
    gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(right_path, gloss)

    p.setPen(QPen(QColor(255, 255, 255, 210), max(1.4, s * 0.015)))
    p.drawPath(right_path)

    # Crisp split divider chevron in the center
    badge_rect = QRectF(s * 0.41, s * 0.44, s * 0.18, s * 0.18)
    badge_path = QPainterPath()
    badge_path.addRoundedRect(badge_rect, s * 0.04, s * 0.04)
    p.fillPath(badge_path, QColor(15, 23, 42, 225))
    p.setPen(QPen(QColor(255, 255, 255, 215), max(1.2, s * 0.012)))
    p.drawPath(badge_path)

    # Left-right split arrows inside center badge
    p.setPen(QPen(QColor("#F8FAFC"), max(1.6, s * 0.022), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    cy = s * 0.53
    p.drawLine(QPointF(s * 0.455, cy), QPointF(s * 0.545, cy))
    p.drawLine(QPointF(s * 0.478, cy - s * 0.028), QPointF(s * 0.452, cy))
    p.drawLine(QPointF(s * 0.478, cy + s * 0.028), QPointF(s * 0.452, cy))
    p.drawLine(QPointF(s * 0.522, cy - s * 0.028), QPointF(s * 0.548, cy))
    p.drawLine(QPointF(s * 0.522, cy + s * 0.028), QPointF(s * 0.548, cy))

    p.end()
    return pix


def create_app_icon() -> QIcon:
    """Create multi-size QIcon for crisp taskbar & titlebar rendering."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_app_icon_pixmap(sz))
    return icon


def export_app_icon_assets(assets_dir: Path) -> None:
    """Write PNG and multi-size Windows ICO icon files into assets_dir."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    pix256 = create_app_icon_pixmap(256)
    png_path = assets_dir / "app_icon.png"
    pix256.save(str(png_path), "PNG")

    # Build a clean multi-size ICO directly from PNG frames (modern Windows Vista+ PNG-in-ICO)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames: list[tuple[int, bytes]] = []
    from PySide6.QtCore import QBuffer, QIODevice

    for sz in sizes:
        px = create_app_icon_pixmap(sz)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        px.save(buf, "PNG")
        frames.append((sz, bytes(buf.data())))
        buf.close()

    header = bytearray()
    header += (0).to_bytes(2, "little")  # reserved
    header += (1).to_bytes(2, "little")  # icon type
    header += len(frames).to_bytes(2, "little")

    offset = 6 + 16 * len(frames)
    entries = bytearray()
    payload = bytearray()
    for sz, data in frames:
        dim = 0 if sz >= 256 else sz
        entries += bytes([dim, dim, 0, 0])
        entries += (1).to_bytes(2, "little")
        entries += (32).to_bytes(2, "little")
        entries += len(data).to_bytes(4, "little")
        entries += offset.to_bytes(4, "little")
        payload += data
        offset += len(data)

    (assets_dir / "app_icon.ico").write_bytes(bytes(header + entries + payload))


def make_glyph_icon(kind: str, color_hex: str, size: int = 18) -> QIcon:
    """Draw crisp geometric line icons (open, copy, sun, moon, eye, export, reset, info)."""
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color_hex), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    s = float(size)
    if kind == "open":
        p.drawRoundedRect(QRectF(2, 5, s - 4, s - 8), 2, 2)
        p.drawLine(QPointF(2, 7.5), QPointF(7.5, 7.5))
        p.drawLine(QPointF(7.5, 7.5), QPointF(9.5, 5))
    elif kind == "copy":
        p.drawRoundedRect(QRectF(6, 5, s - 9, s - 8), 1.8, 1.8)
        p.drawLine(QPointF(4, 13), QPointF(3, 13))
        p.drawLine(QPointF(3, 13), QPointF(3, 3))
        p.drawLine(QPointF(3, 3), QPointF(12, 3))
    elif kind == "sun":
        c = s / 2
        p.drawEllipse(QPointF(c, c), 3.3, 3.3)
        for dx, dy in ((0, -6.5), (0, 6.5), (-6.5, 0), (6.5, 0), (-4.6, -4.6), (4.6, 4.6), (-4.6, 4.6), (4.6, -4.6)):
            p.drawLine(QPointF(c + dx * 0.72, c + dy * 0.72), QPointF(c + dx, c + dy))
    elif kind == "moon":
        path = QPainterPath()
        path.moveTo(s * 0.62, s * 0.18)
        path.cubicTo(s * 0.28, s * 0.24, s * 0.24, s * 0.72, s * 0.56, s * 0.80)
        path.cubicTo(s * 0.74, s * 0.84, s * 0.84, s * 0.70, s * 0.82, s * 0.62)
        path.cubicTo(s * 0.56, s * 0.68, s * 0.44, s * 0.44, s * 0.62, s * 0.18)
        p.drawPath(path)
    elif kind == "export":
        p.drawLine(QPointF(s / 2, 3), QPointF(s / 2, s - 6.5))
        p.drawLine(QPointF(s / 2 - 3.5, 6.5), QPointF(s / 2, 3))
        p.drawLine(QPointF(s / 2 + 3.5, 6.5), QPointF(s / 2, 3))
        p.drawLine(QPointF(3, s - 6), QPointF(3, s - 3))
        p.drawLine(QPointF(3, s - 3), QPointF(s - 3, s - 3))
        p.drawLine(QPointF(s - 3, s - 3), QPointF(s - 3, s - 6))
    elif kind == "reset":
        p.drawArc(QRectF(3.5, 3.5, s - 7, s - 7), 40 * 16, 285 * 16)
        p.drawLine(QPointF(s - 4.2, 4.2), QPointF(s - 4.2, 7.6))
        p.drawLine(QPointF(s - 4.2, 7.6), QPointF(s - 7.6, 7.6))
    elif kind == "spark":
        c = s / 2
        p.drawEllipse(QPointF(c, c), 5.5, 5.5)
        p.drawLine(QPointF(c, c - 3), QPointF(c, c + 3))
        p.drawLine(QPointF(c - 3, c), QPointF(c + 3, c))
    elif kind == "info":
        c = s / 2
        p.drawEllipse(QPointF(c, c), 6.2, 6.2)
        p.drawLine(QPointF(c, c - 0.5), QPointF(c, c + 3.2))
        p.drawPoint(QPointF(c, c - 3.0))

    p.end()
    return QIcon(pix)
