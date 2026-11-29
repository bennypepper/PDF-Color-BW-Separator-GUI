"""Authentic Apple Liquid Glass optical tokens (low-tint blur, saturate 160%, dual specular rims).

Follows the exact iOS 26 / iOS 27 optical Liquid Glass recipe:
- Light tint: ~16-22% white | Dark tint: ~32-38% obsidian
- Two separate inset highlights: full 1px --glass-edge + brighter directional --glass-specular
- Zero blue accents; pure monochrome lighting, blur, and high-contrast ink
- Built-in Solid Panels accessibility fallback
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from PySide6.QtGui import QColor

_RGBA_RE = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.]+)\s*\)")


def parse_qcolor(spec: str) -> QColor:
    """Parse either hex (#RRGGBB / #AARRGGBB) or CSS rgba(r, g, b, a) into a valid QColor."""
    m = _RGBA_RE.fullmatch(spec.strip())
    if m:
        r, g, b, a = int(m.group(1)), int(m.group(2)), int(m.group(3)), float(m.group(4))
        alpha = int(round(a * 255)) if a <= 1.0 else int(round(a))
        return QColor(r, g, b, max(0, min(255, alpha)))
    return QColor(spec)


@dataclass(frozen=True)
class GlassPalette:
    """Calibrated optical tokens for desktop squarish Liquid Glass."""

    mode: str  # "light" or "dark"
    solid: bool  # True = accessibility reduced-transparency solid panels

    # Backdrop base
    canvas_base: str

    # True low-tint Liquid Glass fills (or opaque fallback when solid=True)
    chrome_tint: str
    panel_tint: str
    card_tint: str
    card_hover_tint: str

    # Dual Inset Specular Highlights (Edge Ring + Directional Specular Light Source)
    glass_edge: str
    glass_specular: str
    glass_specular_bounce: str

    # Hairline Dividers
    divider: str

    # High-Contrast Monochrome Ink
    ink_primary: str
    ink_secondary: str
    ink_subtle: str

    # Sculpted Primary Glass Emphasis (NO bright blue; pure optical light & ink)
    primary_bg: str
    primary_hover: str
    primary_fg: str
    primary_border: str
    primary_soft_bg: str

    # Quiet Frosted Semantic Micro-Badges
    badge_color_bg: str
    badge_color_fg: str
    badge_color_dot: str
    badge_bw_bg: str
    badge_bw_fg: str
    badge_bw_dot: str
    badge_paired_bg: str
    badge_paired_fg: str
    badge_paired_dot: str
    badge_manual_bg: str
    badge_manual_fg: str

    # Destructive text
    danger_fg: str

    # Secondary Glass Buttons & Active States
    btn_bg: str
    btn_hover: str
    btn_pressed: str
    btn_border: str
    btn_active_bg: str
    btn_active_fg: str

    # Stepped Slider Track, Ticks & Handle
    track_bg: str
    track_fill: str
    tick_color: str
    tick_default_color: str
    handle_bg: str
    handle_border: str
    handle_grip: str


def get_palette(mode: str, *, solid: bool = False) -> GlassPalette:
    """Return calibrated Light or Dark Liquid Glass (or Solid accessibility) palette."""
    if mode == "dark":
        return GlassPalette(
            mode="dark",
            solid=solid,
            canvas_base="#0B0B0D",
            chrome_tint="rgba(22, 22, 26, 0.94)" if solid else "rgba(20, 20, 24, 0.34)",
            panel_tint="rgba(24, 24, 28, 0.95)" if solid else "rgba(20, 20, 24, 0.38)",
            card_tint="rgba(30, 30, 35, 0.94)" if solid else "rgba(26, 26, 31, 0.32)",
            card_hover_tint="rgba(40, 40, 46, 0.96)" if solid else "rgba(46, 46, 54, 0.44)",
            glass_edge="rgba(255, 255, 255, 0.16)" if solid else "rgba(255, 255, 255, 0.20)",
            glass_specular="rgba(255, 255, 255, 0.22)" if solid else "rgba(255, 255, 255, 0.46)",
            glass_specular_bounce="rgba(255, 255, 255, 0.10)" if solid else "rgba(255, 255, 255, 0.22)",
            divider="rgba(255, 255, 255, 0.10)",
            ink_primary="#F5F5F7",
            ink_secondary="#D1D1D6",
            ink_subtle="#98989F",
            primary_bg="rgba(255, 255, 255, 0.90)" if solid else "rgba(255, 255, 255, 0.20)",
            primary_hover="rgba(255, 255, 255, 1.00)" if solid else "rgba(255, 255, 255, 0.30)",
            primary_fg="#0A0A0C" if solid else "#FFFFFF",
            primary_border="rgba(255, 255, 255, 0.45)",
            primary_soft_bg="rgba(255, 255, 255, 0.12)",
            badge_color_bg="rgba(248, 113, 113, 0.16)",
            badge_color_fg="#FCA5A5",
            badge_color_dot="#F87171",
            badge_bw_bg="rgba(255, 255, 255, 0.09)",
            badge_bw_fg="#E5E5EA",
            badge_bw_dot="#AEAEB2",
            badge_paired_bg="rgba(251, 191, 36, 0.16)",
            badge_paired_fg="#FDE68A",
            badge_paired_dot="#FBBF24",
            badge_manual_bg="rgba(245, 245, 247, 0.88)",
            badge_manual_fg="#0A0A0C",
            danger_fg="#FCA5A5",
            btn_bg="rgba(255, 255, 255, 0.07)",
            btn_hover="rgba(255, 255, 255, 0.15)",
            btn_pressed="rgba(255, 255, 255, 0.22)",
            btn_border="rgba(255, 255, 255, 0.16)",
            btn_active_bg="rgba(255, 255, 255, 0.19)",
            btn_active_fg="#FFFFFF",
            track_bg="rgba(255, 255, 255, 0.16)",
            track_fill="rgba(255, 255, 255, 0.86)",
            tick_color="rgba(255, 255, 255, 0.34)",
            tick_default_color="#FFFFFF",
            handle_bg="#FFFFFF",
            handle_border="rgba(255, 255, 255, 0.90)",
            handle_grip="#141416",
        )

    return GlassPalette(
        mode="light",
        solid=solid,
        canvas_base="#D8DAE0",
        chrome_tint="rgba(246, 246, 249, 0.94)" if solid else "rgba(255, 255, 255, 0.18)",
        panel_tint="rgba(248, 248, 251, 0.95)" if solid else "rgba(255, 255, 255, 0.24)",
        card_tint="rgba(252, 252, 254, 0.94)" if solid else "rgba(255, 255, 255, 0.26)",
        card_hover_tint="rgba(255, 255, 255, 0.98)" if solid else "rgba(255, 255, 255, 0.44)",
        glass_edge="rgba(0, 0, 0, 0.10)" if solid else "rgba(255, 255, 255, 0.42)",
        glass_specular="rgba(255, 255, 255, 0.70)" if solid else "rgba(255, 255, 255, 0.82)",
        glass_specular_bounce="rgba(0, 0, 0, 0.08)" if solid else "rgba(255, 255, 255, 0.48)",
        divider="rgba(0, 0, 0, 0.09)",
        ink_primary="#0E0E10",
        ink_secondary="#333338",
        ink_subtle="#585860",
        primary_bg="rgba(18, 18, 22, 0.92)" if solid else "rgba(18, 18, 22, 0.78)",
        primary_hover="rgba(18, 18, 22, 1.00)" if solid else "rgba(18, 18, 22, 0.90)",
        primary_fg="#FFFFFF",
        primary_border="rgba(255, 255, 255, 0.34)",
        primary_soft_bg="rgba(0, 0, 0, 0.08)",
        badge_color_bg="rgba(220, 38, 38, 0.11)",
        badge_color_fg="#991B1B",
        badge_color_dot="#DC2626",
        badge_bw_bg="rgba(0, 0, 0, 0.07)",
        badge_bw_fg="#1F1F23",
        badge_bw_dot="#52525B",
        badge_paired_bg="rgba(180, 83, 9, 0.12)",
        badge_paired_fg="#92400E",
        badge_paired_dot="#D97706",
        badge_manual_bg="rgba(18, 18, 22, 0.82)",
        badge_manual_fg="#FFFFFF",
        danger_fg="#B91C1C",
        btn_bg="rgba(255, 255, 255, 0.28)",
        btn_hover="rgba(255, 255, 255, 0.50)",
        btn_pressed="rgba(255, 255, 255, 0.65)",
        btn_border="rgba(255, 255, 255, 0.52)",
        btn_active_bg="rgba(255, 255, 255, 0.66)",
        btn_active_fg="#0E0E10",
        track_bg="rgba(0, 0, 0, 0.14)",
        track_fill="rgba(18, 18, 22, 0.84)",
        tick_color="rgba(0, 0, 0, 0.30)",
        tick_default_color="#0E0E10",
        handle_bg="#FFFFFF",
        handle_border="rgba(18, 18, 22, 0.78)",
        handle_grip="#0E0E10",
    )


def build_stylesheet(p: GlassPalette) -> str:
    """Build pure monochrome desktop Liquid Glass Qt stylesheet (6-8px squarish radii)."""
    scroll_handle = "rgba(0, 0, 0, 0.22)" if p.mode == "light" else "rgba(255, 255, 255, 0.22)"
    scroll_hover = "rgba(0, 0, 0, 0.38)" if p.mode == "light" else "rgba(255, 255, 255, 0.38)"
    tooltip_bg = "rgba(18, 18, 22, 0.92)" if p.mode == "light" else "rgba(245, 245, 247, 0.94)"
    tooltip_fg = "#FFFFFF" if p.mode == "light" else "#0A0A0C"
    btn_top_border = "rgba(255, 255, 255, 0.78)" if p.mode == "light" else "rgba(255, 255, 255, 0.32)"

    return f"""
    QWidget {{
        font-family: "Segoe UI", "SF Pro Text", "Inter", "Helvetica Neue", Arial, sans-serif;
        font-size: 13px;
        color: {p.ink_primary};
    }}

    QMainWindow, QDialog {{
        background: transparent;
    }}

    QLabel {{
        background: transparent;
        color: {p.ink_primary};
    }}

    QLabel[role="secondary"] {{
        color: {p.ink_secondary};
        font-size: 12px;
    }}

    QLabel[role="subtle"] {{
        color: {p.ink_subtle};
        font-size: 11px;
    }}

    QLabel[role="sectionTitle"] {{
        color: {p.ink_secondary};
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.7px;
    }}

    QLabel[role="title"] {{
        color: {p.ink_primary};
        font-size: 14px;
        font-weight: 700;
    }}

    QLabel[role="heroTitle"] {{
        color: {p.ink_primary};
        font-size: 21px;
        font-weight: 700;
    }}

    QPushButton {{
        background-color: {p.btn_bg};
        color: {p.ink_primary};
        border: 1px solid {p.btn_border};
        border-top: 1px solid {btn_top_border};
        border-radius: 6px;
        padding: 5px 11px;
        font-weight: 600;
        min-height: 20px;
    }}

    QPushButton:hover {{
        background-color: {p.btn_hover};
    }}

    QPushButton:pressed {{
        background-color: {p.btn_pressed};
    }}

    QPushButton:disabled {{
        color: {p.ink_subtle};
        background-color: transparent;
        border: 1px solid {p.divider};
    }}

    QPushButton[variant="primary"] {{
        background-color: {p.primary_bg};
        color: {p.primary_fg};
        border: 1px solid {p.primary_border};
        border-top: 1px solid {btn_top_border};
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: 700;
    }}

    QPushButton[variant="primary"]:hover {{
        background-color: {p.primary_hover};
    }}

    QPushButton[variant="primary"]:disabled {{
        background-color: {p.divider};
        color: {p.ink_subtle};
        border: 1px solid transparent;
    }}

    QPushButton[variant="danger"] {{
        background-color: rgba(220, 38, 38, 0.14);
        color: {p.danger_fg};
        border: 1px solid rgba(220, 38, 38, 0.28);
    }}

    QPushButton[variant="danger"]:hover {{
        background-color: rgba(220, 38, 38, 0.24);
    }}

    QPushButton[variant="tab"] {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 5px;
        padding: 4px 10px;
        color: {p.ink_secondary};
        font-weight: 600;
        font-size: 12px;
    }}

    QPushButton[variant="tab"]:hover {{
        background-color: {p.btn_bg};
        color: {p.ink_primary};
    }}

    QPushButton[variant="tab"][active="true"] {{
        background-color: {p.btn_active_bg};
        border: 1px solid {p.btn_border};
        border-top: 1px solid {btn_top_border};
        color: {p.btn_active_fg};
        font-weight: 700;
    }}

    QPushButton[variant="segment"] {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 5px;
        padding: 4px 8px;
        color: {p.ink_secondary};
        font-weight: 600;
        font-size: 12px;
    }}

    QPushButton[variant="segment"]:hover {{
        background-color: {p.btn_bg};
        color: {p.ink_primary};
    }}

    QPushButton[variant="segment"][active="true"] {{
        background-color: {p.primary_bg};
        color: {p.primary_fg};
        border: 1px solid {p.primary_border};
        border-top: 1px solid {btn_top_border};
        font-weight: 700;
    }}

    QPushButton[variant="icon"] {{
        padding: 4px 8px;
        min-width: 26px;
        min-height: 20px;
    }}

    QProgressBar {{
        border: 1px solid {p.btn_border};
        border-radius: 4px;
        background-color: {p.track_bg};
        height: 6px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: {p.track_fill};
        border-radius: 3px;
    }}

    QListView {{
        background: transparent;
        border: none;
        outline: none;
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}

    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 4px 1px 4px 1px;
    }}

    QScrollBar::handle:vertical {{
        background: {scroll_handle};
        border-radius: 3px;
        min-height: 36px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {scroll_hover};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}

    QLineEdit {{
        background-color: {p.btn_bg};
        color: {p.ink_primary};
        border: 1px solid {p.btn_border};
        border-radius: 5px;
        padding: 6px 10px;
        selection-background-color: {p.primary_bg};
        selection-color: {p.primary_fg};
    }}

    QToolTip {{
        background-color: {tooltip_bg};
        color: {tooltip_fg};
        border: none;
        border-radius: 4px;
        padding: 5px 8px;
        font-size: 12px;
    }}
    """
