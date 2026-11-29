"""Crisp HiDPI geometric line icons & custom application icon matching the redesign mockup."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)


def create_app_icon_pixmap(size: int = 256) -> QPixmap:
    """Render clean squarish app icon: dark plate with crisp B&W sheet and color sheet."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    s = float(size)
    margin = s * 0.04
    bg = QRectF(margin, margin, s - 2 * margin, s - 2 * margin)
    r = s * 0.22
    bg_path = QPainterPath()
    bg_path.addRoundedRect(bg, r, r)
    p.fillPath(bg_path, QColor("#17191D"))

    # Crisp subtle white specular border
    p.setPen(QPen(QColor(255, 255, 255, 42), max(1.2, s * 0.01)))
    p.drawPath(bg_path)

    # Left B&W sheet
    left = QRectF(s * 0.21, s * 0.23, s * 0.39, s * 0.53)
    lp = QPainterPath()
    lp.addRoundedRect(left, s * 0.05, s * 0.05)
    p.fillPath(lp, QColor("#F4F5F6"))

    # Subtle text lines on B&W sheet
    p.setPen(QPen(QColor("#555B64"), max(1.5, s * 0.032), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(s * 0.29, s * 0.37), QPointF(s * 0.47, s * 0.37))
    p.drawLine(QPointF(s * 0.29, s * 0.46), QPointF(s * 0.39, s * 0.46))
    p.drawLine(QPointF(s * 0.29, s * 0.55), QPointF(s * 0.39, s * 0.55))

    # Overlapping Color sheet (refined sky blue)
    right = QRectF(s * 0.41, s * 0.31, s * 0.39, s * 0.53)
    rp = QPainterPath()
    rp.addRoundedRect(right, s * 0.05, s * 0.05)
    p.fillPath(rp, QColor(74, 156, 240, 236))

    p.end()
    return pix


def create_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_app_icon_pixmap(sz))
    return icon


def export_app_icon_assets(assets_dir: Path) -> None:
    """Write PNG and multi-size Windows ICO assets."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    create_app_icon_pixmap(256).save(str(assets_dir / "app_icon.png"), "PNG")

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
    """Draw crisp 1.6px geometric icons matching the HTML mockup's SVG icon set."""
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

    k = size / 24.0
    if kind == "home":
        path = QPainterPath()
        path.moveTo(3 * k, 11 * k)
        path.lineTo(12 * k, 4 * k)
        path.lineTo(21 * k, 11 * k)
        p.drawPath(path)
        body = QPainterPath()
        body.moveTo(6 * k, 10 * k)
        body.lineTo(6 * k, 20 * k)
        body.lineTo(18 * k, 20 * k)
        body.lineTo(18 * k, 10 * k)
        p.drawPath(body)
    elif kind == "filter":
        p.drawLine(QPointF(4 * k, 7 * k), QPointF(20 * k, 7 * k))
        p.drawLine(QPointF(7 * k, 12 * k), QPointF(17 * k, 12 * k))
        p.drawLine(QPointF(10 * k, 17 * k), QPointF(14 * k, 17 * k))
    elif kind == "copy":
        p.drawRoundedRect(QRectF(9 * k, 9 * k, 11 * k, 11 * k), 2 * k, 2 * k)
        back = QPainterPath()
        back.moveTo(15 * k, 9 * k)
        back.lineTo(15 * k, 5 * k)
        back.lineTo(5 * k, 5 * k)
        back.lineTo(5 * k, 15 * k)
        back.lineTo(9 * k, 15 * k)
        p.drawPath(back)
    elif kind == "side":
        p.drawRoundedRect(QRectF(3 * k, 5 * k, 18 * k, 14 * k), 3 * k, 3 * k)
        p.drawLine(QPointF(15 * k, 5 * k), QPointF(15 * k, 19 * k))
    elif kind == "more":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color_hex))
        for cx in (6.0, 12.0, 18.0):
            p.drawEllipse(QPointF(cx * k, 12 * k), 1.45 * k, 1.45 * k)
    elif kind == "grid":
        for x, y in ((4, 4), (13, 4), (4, 13), (13, 13)):
            p.drawRoundedRect(QRectF(x * k, y * k, 7 * k, 7 * k), 1.2 * k, 1.2 * k)
    elif kind == "chev_right":
        p.drawLine(QPointF(9 * k, 5 * k), QPointF(16 * k, 12 * k))
        p.drawLine(QPointF(16 * k, 12 * k), QPointF(9 * k, 19 * k))
    elif kind == "chev_down":
        p.drawLine(QPointF(5 * k, 9 * k), QPointF(12 * k, 16 * k))
        p.drawLine(QPointF(12 * k, 16 * k), QPointF(19 * k, 9 * k))
    elif kind == "doc":
        doc_p = QPainterPath()
        doc_p.moveTo(6 * k, 3 * k)
        doc_p.lineTo(14 * k, 3 * k)
        doc_p.lineTo(18 * k, 7 * k)
        doc_p.lineTo(18 * k, 21 * k)
        doc_p.lineTo(6 * k, 21 * k)
        doc_p.closeSubpath()
        p.drawPath(doc_p)
        p.drawLine(QPointF(14 * k, 3 * k), QPointF(14 * k, 8 * k))
        p.drawLine(QPointF(14 * k, 8 * k), QPointF(18 * k, 8 * k))
    elif kind == "link":
        p.drawRoundedRect(QRectF(4 * k, 9 * k, 9 * k, 6 * k), 3 * k, 3 * k)
        p.drawRoundedRect(QRectF(11 * k, 9 * k, 9 * k, 6 * k), 3 * k, 3 * k)

    p.end()
    return QIcon(pix)
