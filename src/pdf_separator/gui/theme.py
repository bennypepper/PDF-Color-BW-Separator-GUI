"""Apple-HIG-aligned Liquid Glass design tokens & QSS (matching pdf-separator-redesign mockup).

Key architectural rules:
- Glass belongs strictly on the floating control layer (toolbar, summary/zoom capsules,
  floating inspector, popovers, dialogs). Content layer (canvas, grid, page cards) is non-glass.
- Quiet neutral canvas (#E9EBEE Light / #1A1C1F Dark) lets PDF pages provide visual interest.
- Single clear accent for primary Export/Open CTA, active selection ring, switches, and links.
- macOS 27 Glass appearance slider (tint 0.45..0.95, default 0.76) + Reduce transparency toggle.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from PySide6.QtGui import QColor

_RGBA_RE = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.]+)\s*\)")


def parse_qcolor(spec: str) -> QColor:
    """Parse hex (#RRGGBB / #AARRGGBB) or CSS rgba(r, g, b, a) into a valid QColor."""
    m = _RGBA_RE.fullmatch(spec.strip())
    if m:
        r, g, b, a = int(m.group(1)), int(m.group(2)), int(m.group(3)), float(m.group(4))
        alpha = int(round(a * 255)) if a <= 1.0 else int(round(a))
        return QColor(r, g, b, max(0, min(255, alpha)))
    return QColor(spec)


@dataclass(frozen=True)
class ThemeTokens:
    """Complete color, glass tint, and elevation token set for Light and Dark modes."""

    mode: str  # "light" or "dark"
    tint: float  # 0.45 .. 0.95 (macOS 27 Clear -> Tinted slider)
    solid: bool  # True = Reduce transparency (opaque solid panels)

    canvas: str
    text: str
    text2: str
    text2_on_bar: str  # slightly higher contrast on dark floating bars over white pages
    line: str

    accent: str
    on_accent: str
    accent_soft: str

    fill: str
    fill_hover: str
    seg_on: str
    solid_surface: str

    warn: str
    warn_bg: str

    spec_top: str
    spec_edge: str
    shadow_col: str

    def glass_alpha(self, *, role: str) -> float:
        """Compute calibrated alpha for floating bar, inspector, popover, or dialog."""
        if self.solid:
            return 1.0
        if role == "popover":
            return 0.93
        if role == "dialog":
            return 0.96
        if role == "inspector":
            return min(1.0, self.tint + 0.16)
        # Floating toolbar / summary / zoom over scrolling white PDF pages:
        # Dark glass gets +0.12 extra tint for effortless legibility when white pages pass beneath
        extra = 0.12 if self.mode == "dark" else 0.0
        return min(1.0, self.tint + extra)

    def glass_fill_qcolor(self, *, role: str) -> QColor:
        c = QColor(self.solid_surface)
        c.setAlphaF(self.glass_alpha(role=role))
        return c


def get_tokens(mode: str, *, tint: float = 0.76, solid: bool = False) -> ThemeTokens:
    """Return Light or Dark ThemeTokens tuned with the user's glass tint & solid settings."""
    clamped_tint = max(0.45, min(0.95, float(tint)))
    if mode == "dark":
        return ThemeTokens(
            mode="dark",
            tint=clamped_tint,
            solid=solid,
            canvas="#1A1C1F",
            text="#F3F4F6",
            text2="#BAC0C9",
            text2_on_bar="#D5D9DF",
            line="rgba(255, 255, 255, 0.12)",
            accent="#62ADFF",
            on_accent="#03172B",
            accent_soft="rgba(98, 173, 255, 0.20)",
            fill="rgba(255, 255, 255, 0.08)",
            fill_hover="rgba(255, 255, 255, 0.14)",
            seg_on="#555A63",
            solid_surface="#292C31",
            warn="#FFD37A",
            warn_bg="#473411",
            spec_top="rgba(255, 255, 255, 0.20)",
            spec_edge="rgba(255, 255, 255, 0.11)",
            shadow_col="rgba(0, 0, 0, 0.45)",
        )
    return ThemeTokens(
        mode="light",
        tint=clamped_tint,
        solid=solid,
        canvas="#E9EBEE",
        text="#16181B",
        text2="#454B54",
        text2_on_bar="#454B54",
        line="rgba(0, 0, 0, 0.11)",
        accent="#0062C4",
        on_accent="#FFFFFF",
        accent_soft="rgba(0, 98, 196, 0.13)",
        fill="rgba(20, 30, 45, 0.07)",
        fill_hover="rgba(20, 30, 45, 0.12)",
        seg_on="#FFFFFF",
        solid_surface="#F8F9FA",
        warn="#7A4B00",
        warn_bg="#FFE8B3",
        spec_top="rgba(255, 255, 255, 0.65)",
        spec_edge="rgba(255, 255, 255, 0.30)",
        shadow_col="rgba(0, 0, 0, 0.16)",
    )


def build_stylesheet(t: ThemeTokens) -> str:
    """Build clean, border-restrained stylesheet matching the redesign mockup."""
    scroll_handle = "rgba(0, 0, 0, 0.22)" if t.mode == "light" else "rgba(255, 255, 255, 0.22)"
    scroll_hover = "rgba(0, 0, 0, 0.38)" if t.mode == "light" else "rgba(255, 255, 255, 0.38)"
    tooltip_bg = "#16181B" if t.mode == "light" else "#F3F4F6"
    tooltip_fg = "#FFFFFF" if t.mode == "light" else "#16181B"

    return f"""
    QWidget {{
        font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", system-ui, sans-serif;
        font-size: 13px;
        color: {t.text};
    }}

    QMainWindow {{
        background-color: {t.canvas};
    }}

    QLabel {{
        background: transparent;
        color: {t.text};
    }}

    QLabel[role="note"] {{
        color: {t.text2};
        font-size: 12px;
    }}

    QLabel[role="docTitle"] {{
        color: {t.text};
        font-size: 13px;
        font-weight: 600;
    }}

    QLabel[role="docMeta"] {{
        color: {t.text2_on_bar};
        font-size: 12px;
    }}

    QLabel[role="h1"] {{
        color: {t.text};
        font-size: 24px;
        font-weight: 600;
    }}

    QLabel[role="h2"] {{
        color: {t.text};
        font-size: 16px;
        font-weight: 600;
    }}

    QLabel[role="h3"] {{
        color: {t.text};
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton {{
        background-color: transparent;
        color: {t.text};
        border: none;
        border-radius: 15px;
        padding: 0 13px;
        min-height: 30px;
        font-weight: 500;
    }}

    QPushButton:hover {{
        background-color: {t.fill};
    }}

    QPushButton:pressed {{
        background-color: {t.fill_hover};
    }}

    QPushButton:disabled {{
        color: {t.text2};
        background-color: transparent;
    }}

    QPushButton[variant="primary"] {{
        background-color: {t.accent};
        color: {t.on_accent};
        font-weight: 600;
        border-radius: 16px;
        min-height: 32px;
        padding: 0 16px;
    }}

    QPushButton[variant="primary"]:hover {{
        background-color: {t.accent};
    }}

    QPushButton[variant="primary"]:disabled {{
        background-color: {t.fill};
        color: {t.text2};
    }}

    QPushButton[variant="heroPrimary"] {{
        background-color: {t.accent};
        color: {t.on_accent};
        font-weight: 600;
        font-size: 14px;
        border-radius: 20px;
        min-height: 40px;
        padding: 0 24px;
    }}

    QPushButton[variant="quiet"] {{
        background-color: {t.fill};
        color: {t.text};
        border-radius: 15px;
        min-height: 30px;
        padding: 0 14px;
    }}

    QPushButton[variant="quiet"]:hover {{
        background-color: {t.fill_hover};
    }}

    QPushButton[variant="icon"] {{
        padding: 0px;
        min-width: 32px;
        max-width: 32px;
        min-height: 32px;
        max-height: 32px;
        border-radius: 16px;
    }}

    QPushButton[variant="icon"][active="true"] {{
        background-color: {t.accent_soft};
    }}

    QPushButton[variant="review"] {{
        background-color: {t.warn_bg};
        color: {t.warn};
        font-weight: 600;
        border-radius: 15px;
        min-height: 30px;
        padding: 0 12px;
    }}

    QPushButton[variant="review"]:hover {{
        background-color: {t.warn_bg};
    }}

    QPushButton[variant="link"] {{
        background: transparent;
        color: {t.accent};
        font-weight: 600;
        padding: 2px 6px;
        min-height: 24px;
        border-radius: 6px;
    }}

    QPushButton[variant="link"]:hover {{
        background-color: {t.accent_soft};
    }}

    QPushButton[variant="recent"] {{
        background-color: {t.fill};
        border-radius: 14px;
        padding: 10px 14px;
        min-height: 44px;
        text-align: left;
    }}

    QPushButton[variant="recent"]:hover {{
        background-color: {t.fill_hover};
    }}

    QPushButton[variant="disclose"] {{
        background: transparent;
        color: {t.text};
        font-weight: 600;
        font-size: 13px;
        padding: 4px 2px;
        min-height: 26px;
        text-align: left;
        border-radius: 6px;
    }}

    QPushButton[variant="disclose"]:hover {{
        background-color: {t.fill};
    }}

    QPushButton[variant="menuItem"] {{
        background: transparent;
        color: {t.text};
        border-radius: 9px;
        padding: 7px 12px;
        min-height: 28px;
        text-align: left;
        font-weight: 500;
    }}

    QPushButton[variant="menuItem"]:hover {{
        background-color: {t.accent_soft};
    }}

    QPushButton[variant="segBtn"] {{
        background: transparent;
        color: {t.text};
        border: none;
        border-radius: 13px;
        min-height: 26px;
        max-height: 26px;
        padding: 0 11px;
        font-weight: 500;
        font-size: 13px;
    }}

    QPushButton[variant="segBtn"]:hover {{
        background-color: {t.fill};
    }}

    QPushButton[variant="segBtn"][active="true"] {{
        background-color: {t.seg_on};
        color: {t.text};
        font-weight: 600;
    }}

    QSlider::groove:horizontal {{
        height: 4px;
        border-radius: 2px;
        background: {t.fill_hover};
    }}

    QSlider::sub-page:horizontal {{
        height: 4px;
        border-radius: 2px;
        background: {t.accent};
    }}

    QSlider::handle:horizontal {{
        width: 14px;
        height: 14px;
        margin: -5px 0;
        border-radius: 7px;
        background: #FFFFFF;
        border: 1.5px solid {t.accent};
    }}

    QProgressBar {{
        border: none;
        border-radius: 3px;
        background-color: {t.fill_hover};
        height: 5px;
    }}

    QProgressBar::chunk {{
        background-color: {t.accent};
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
        margin: 6px 2px 6px 2px;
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

    QToolTip {{
        background-color: {tooltip_bg};
        color: {tooltip_fg};
        border: none;
        border-radius: 6px;
        padding: 5px 9px;
        font-size: 12px;
    }}
    """
