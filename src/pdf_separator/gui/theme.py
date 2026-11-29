"""Pure Monochrome Desktop Liquid Glass design tokens & QSS (Alabaster Light & Obsidian Dark).

Zero saturated brand-blue accents or pastel washes: legibility and visual hierarchy
come from optical glass translucency, live backdrop blur, neutral white specular
rims, and high-contrast monochrome ink (Obsidian on Light, Pure Alabaster on Dark).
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
    """Calibrated monochrome optical tokens for desktop squarish Liquid Glass."""

    mode: str  # "light" or "dark"

    # Neutral Architectural Studio Backdrop (subtle light depth, zero colored wash)
    canvas_base: str
    orb_colors: tuple[tuple[str, float, float, float, float], ...]  # (hex, alpha, cx, cy, radius)

    # Floating Glass Chrome (true translucent frost over live blur)
    chrome_top: str
    chrome_bottom: str

    # Side Inspector / Elevated Panel Glass
    panel_top: str
    panel_bottom: str

    # Thumbnail Tile Glass
    card_top: str
    card_bottom: str
    card_hover_top: str
    card_hover_bottom: str

    # Neutral Specular Rim Stops
    rim_top: str
    rim_mid: str
    rim_bottom: str

    # Hairline Dividers
    divider: str

    # High-Contrast Monochrome Ink (WCAG AA+)
    ink_primary: str
    ink_secondary: str
    ink_subtle: str

    # Monochrome Primary Controls (Obsidian in Light, Alabaster White in Dark)
    primary_bg: str
    primary_hover: str
    primary_fg: str
    primary_soft_bg: str

    # Quiet Frosted Semantic Micro-Badges (dot + text, never loud neon blocks)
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

    # Destructive / Cancel text
    danger_fg: str

    # Glass Buttons & Active States
    btn_bg: str
    btn_hover: str
    btn_pressed: str
    btn_border: str
    btn_active_bg: str
    btn_active_fg: str

    # Stepped Slider Track, Ticks & Handle (Pure Monochrome)
    track_bg: str
    tick_color: str
    tick_default_color: str
    handle_bg: str
    handle_border: str
    handle_grip: str


LIGHT_PALETTE = GlassPalette(
    mode="light",
    canvas_base="#E6E7EB",
    orb_colors=(
        ("#FFFFFF", 0.72, 0.16, 0.14, 0.52),
        ("#D2D4DC", 0.46, 0.86, 0.20, 0.46),
        ("#F7F7FA", 0.58, 0.74, 0.84, 0.48),
        ("#CFD2DA", 0.42, 0.18, 0.86, 0.46),
    ),
    chrome_top="#9EFFFFFF",       # 62% pure neutral frosted white
    chrome_bottom="#7CF6F7F9",    # 49% translucent frost
    panel_top="#ADFFFFFF",        # 68% crisp frosted glass for controls
    panel_bottom="#8CF5F6F8",     # 55%
    card_top="#96FFFFFF",         # 59%
    card_bottom="#6EF4F5F8",      # 43%
    card_hover_top="#CCFFFFFF",
    card_hover_bottom="#9EF7F8FA",
    rim_top="#FAFFFFFF",          # 98% bright top specular edge
    rim_mid="#70FFFFFF",          # 44% soft side catchlight
    rim_bottom="#22000000",       # subtle grounding bottom refraction line
    divider="rgba(0, 0, 0, 0.08)",
    ink_primary="#111113",
    ink_secondary="#3F3F46",
    ink_subtle="#63636B",
    primary_bg="#141416",
    primary_hover="#27272A",
    primary_fg="#FFFFFF",
    primary_soft_bg="rgba(17, 17, 19, 0.09)",
    badge_color_bg="rgba(220, 38, 38, 0.10)",
    badge_color_fg="#991B1B",
    badge_color_dot="#DC2626",
    badge_bw_bg="rgba(17, 17, 19, 0.07)",
    badge_bw_fg="#27272A",
    badge_bw_dot="#52525B",
    badge_paired_bg="rgba(180, 83, 9, 0.11)",
    badge_paired_fg="#92400E",
    badge_paired_dot="#D97706",
    badge_manual_bg="rgba(20, 20, 22, 0.84)",
    badge_manual_fg="#FFFFFF",
    danger_fg="#B91C1C",
    btn_bg="rgba(255, 255, 255, 0.48)",
    btn_hover="rgba(255, 255, 255, 0.78)",
    btn_pressed="rgba(0, 0, 0, 0.08)",
    btn_border="rgba(0, 0, 0, 0.10)",
    btn_active_bg="rgba(255, 255, 255, 0.88)",
    btn_active_fg="#111113",
    track_bg="rgba(0, 0, 0, 0.13)",
    tick_color="rgba(0, 0, 0, 0.28)",
    tick_default_color="#111113",
    handle_bg="#FFFFFF",
    handle_border="#141416",
    handle_grip="#141416",
)


DARK_PALETTE = GlassPalette(
    mode="dark",
    canvas_base="#09090B",
    orb_colors=(
        ("#27272D", 0.44, 0.18, 0.16, 0.50),
        ("#1C1C21", 0.38, 0.84, 0.18, 0.46),
        ("#222227", 0.34, 0.78, 0.86, 0.46),
        ("#18181C", 0.36, 0.20, 0.84, 0.44),
    ),
    chrome_top="#94202024",       # 58% smoked neutral obsidian glass
    chrome_bottom="#73121215",    # 45%
    panel_top="#A61E1E22",        # 65% smoked glass for crisp controls
    panel_bottom="#85111114",     # 52%
    card_top="#70242428",         # 44%
    card_bottom="#52161619",      # 32%
    card_hover_top="#942C2C32",
    card_hover_bottom="#701E1E22",
    rim_top="#3DFFFFFF",          # 24% refined white top specular rim
    rim_mid="#14FFFFFF",          # 8% subtle sides
    rim_bottom="#24FFFFFF",       # 14% bottom bounce
    divider="rgba(255, 255, 255, 0.09)",
    ink_primary="#F5F5F7",
    ink_secondary="#C7C7CC",
    ink_subtle="#8E8E93",
    primary_bg="#F5F5F7",
    primary_hover="#FFFFFF",
    primary_fg="#0A0A0C",
    primary_soft_bg="rgba(255, 255, 255, 0.13)",
    badge_color_bg="rgba(248, 113, 113, 0.15)",
    badge_color_fg="#FCA5A5",
    badge_color_dot="#F87171",
    badge_bw_bg="rgba(255, 255, 255, 0.08)",
    badge_bw_fg="#E4E4E7",
    badge_bw_dot="#A1A1AA",
    badge_paired_bg="rgba(251, 191, 36, 0.15)",
    badge_paired_fg="#FDE68A",
    badge_paired_dot="#FBBF24",
    badge_manual_bg="rgba(245, 245, 247, 0.90)",
    badge_manual_fg="#0A0A0C",
    danger_fg="#FCA5A5",
    btn_bg="rgba(255, 255, 255, 0.07)",
    btn_hover="rgba(255, 255, 255, 0.14)",
    btn_pressed="rgba(255, 255, 255, 0.20)",
    btn_border="rgba(255, 255, 255, 0.13)",
    btn_active_bg="rgba(255, 255, 255, 0.18)",
    btn_active_fg="#FFFFFF",
    track_bg="rgba(255, 255, 255, 0.16)",
    tick_color="rgba(255, 255, 255, 0.30)",
    tick_default_color="#F5F5F7",
    handle_bg="#F5F5F7",
    handle_border="#FFFFFF",
    handle_grip="#0A0A0C",
)


def get_palette(mode: str) -> GlassPalette:
    return DARK_PALETTE if mode == "dark" else LIGHT_PALETTE


def build_stylesheet(p: GlassPalette) -> str:
    """Build crisp, desktop-squarish (4-8px radius) pure monochrome Liquid Glass QSS."""
    scroll_handle = "rgba(0, 0, 0, 0.22)" if p.mode == "light" else "rgba(255, 255, 255, 0.20)"
    scroll_hover = "rgba(0, 0, 0, 0.38)" if p.mode == "light" else "rgba(255, 255, 255, 0.36)"
    tooltip_bg = "rgba(17, 17, 19, 0.94)" if p.mode == "light" else "rgba(245, 245, 247, 0.96)"
    tooltip_fg = "#FFFFFF" if p.mode == "light" else "#0A0A0C"
    primary_border = "rgba(255, 255, 255, 0.16)" if p.mode == "light" else "rgba(255, 255, 255, 0.40)"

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
        border: 1px solid {primary_border};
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
        background-color: rgba(220, 38, 38, 0.10);
        color: {p.danger_fg};
        border: 1px solid rgba(220, 38, 38, 0.24);
    }}

    QPushButton[variant="danger"]:hover {{
        background-color: rgba(220, 38, 38, 0.18);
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
        border: 1px solid {primary_border};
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
        background-color: {p.primary_bg};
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
