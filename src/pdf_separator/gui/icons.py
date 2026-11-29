"""Crisp HiDPI programmatic vector icons & sleek monochrome Liquid Glass app icon."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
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
    """Render the custom squarish monochrome Liquid Glass split B&W / Color app icon."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    s = float(size)
    margin = s * 0.06
    bg_rect = QRectF(margin, margin, s - 2 * margin, s - 2 * margin)
    radius = s * 0.18

    # Smoked obsidian glass base plate (pure neutral monochrome)
    bg_grad = QLinearGradient(bg_rect.topLeft(), bg_rect.bottomRight())
    bg_grad.setColorAt(0.0, QColor("#27272B"))
    bg_grad.setColorAt(0.5, QColor("#141417"))
    bg_grad.setColorAt(1.0, QColor("#09090B"))
    bg_path = QPainterPath()
    bg_path.addRoundedRect(bg_rect, radius, radius)
    p.fillPath(bg_path, bg_grad)

    # Outer neutral white specular rim
    rim_grad = QLinearGradient(bg_rect.topLeft(), bg_rect.bottomLeft())
    rim_grad.setColorAt(0.0, QColor(255, 255, 255, 165))
    rim_grad.setColorAt(0.5, QColor(255, 255, 255, 35))
    rim_grad.setColorAt(1.0, QColor(255, 255, 255, 85))
    p.setPen(QPen(rim_grad, max(1.5, s * 0.014)))
    p.drawPath(bg_path)

    # Left sheet: Frosted B&W monochrome page
    left_rect = QRectF(s * 0.19, s * 0.24, s * 0.34, s * 0.50)
    left_path = QPainterPath()
    left_path.addRoundedRect(left_rect, s * 0.042, s * 0.042)
    bw_grad = QLinearGradient(left_rect.topLeft(), left_rect.bottomRight())
    bw_grad.setColorAt(0.0, QColor("#FAFAFC"))
    bw_grad.setColorAt(1.0, QColor("#D4D4D8"))
    p.fillPath(left_path, bw_grad)
    p.setPen(QPen(QColor(255, 255, 255, 220), max(1.2, s * 0.010)))
    p.drawPath(left_path)

    # Crisp grayscale text lines on left sheet
    p.setPen(
        QPen(
            QColor("#3F3F46"),
            max(1.5, s * 0.020),
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
    )
    for i, frac in enumerate((0.36, 0.45, 0.54, 0.63)):
        line_w = s * (0.20 if i != 3 else 0.13)
        p.drawLine(QPointF(s * 0.25, s * frac), QPointF(s * 0.25 + line_w, s * frac))

    # Right overlapping sheet: Subtle translucent glass prism card
    right_rect = QRectF(s * 0.47, s * 0.28, s * 0.34, s * 0.50)
    right_path = QPainterPath()
    right_path.addRoundedRect(right_rect, s * 0.042, s * 0.042)
    col_grad = QLinearGradient(right_rect.topLeft(), right_rect.bottomRight())
    col_grad.setColorAt(0.0, QColor("#E4E4E7"))
    col_grad.setColorAt(0.45, QColor("#A1A1AA"))
    col_grad.setColorAt(1.0, QColor("#52525B"))
    p.fillPath(right_path, col_grad)

    # Refined spectral prism band inside right sheet (the only quiet color cue!)
    prism_rect = QRectF(s * 0.52, s * 0.36, s * 0.24, s * 0.18)
    prism_path = QPainterPath()
    prism_path.addRoundedRect(prism_rect, s * 0.024, s * 0.024)
    prism_grad = QLinearGradient(prism_rect.topLeft(), prism_rect.bottomRight())
    prism_grad.setColorAt(0.0, QColor("#F59E0B"))
    prism_grad.setColorAt(0.5, QColor("#EF4444"))
    prism_grad.setColorAt(1.0, QColor("#10B981"))
    p.fillPath(prism_path, prism_grad)

    # Frosted top glass sheen on right sheet
    gloss = QLinearGradient(
        right_rect.topLeft(),
        QPointF(right_rect.left(), right_rect.top() + right_rect.height() * 0.55),
    )
    gloss.setColorAt(0.0, QColor(255, 255, 255, 115))
    gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(right_path, gloss)

    p.setPen(QPen(QColor(255, 255, 255, 200), max(1.3, s * 0.013)))
    p.drawPath(right_path)

    # Center split badge
    badge_rect = QRectF(s * 0.41, s * 0.44, s * 0.18, s * 0.18)
    badge_path = QPainterPath()
    badge_path.addRoundedRect(badge_rect, s * 0.04, s * 0.04)
    p.fillPath(badge_path, QColor(12, 12, 14, 232))
    p.setPen(QPen(QColor(255, 255, 255, 185), max(1.2, s * 0.011)))
    p.drawPath(badge_path)

    p.setPen(
        QPen(
            QColor("#FAFAFA"),
            max(1.6, s * 0.021),
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
    )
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
    pix256.save(str(assets_dir / "app_icon.png"), "PNG")

    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames: list[tuple[int, bytes]] = []
    for sz in sizes:
        px = create_app_icon_pixmap(sz)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        px.save(buf, "PNG")
        frames.append((sz, bytes(buf.data())))
        buf.close()

    header = bytearray()
    header += (0).to_bytes(2, "little")
    header += (1).to_bytes(2, "little")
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
    """Draw crisp geometric SF-inspired line icons."""
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(
        QColor(color_hex),
        1.55,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    s = float(size)
    if kind == "back":
        cy = s / 2
        p.drawLine(QPointF(s - 3.5, cy), QPointF(4.0, cy))
        p.drawLine(QPointF(8.2, cy - 4.2), QPointF(4.0, cy))
        p.drawLine(QPointF(8.2, cy + 4.2), QPointF(4.0, cy))
    elif kind == "open":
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
        for dx, dy in (
            (0, -6.5),
            (0, 6.5),
            (-6.5, 0),
            (6.5, 0),
            (-4.6, -4.6),
            (4.6, 4.6),
            (-4.6, 4.6),
            (4.6, -4.6),
        ):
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
