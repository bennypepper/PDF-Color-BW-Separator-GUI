"""Desktop Liquid Glass design tokens and QSS stylesheet generator (Light & Dark)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GlassPalette:
    """Calibrated optical tokens for desktop squarish Liquid Glass surfaces."""

    mode: str  # "light" or "dark"

    # Ambient Aurora Canvas
    canvas_base: str
    orb_colors: tuple[tuple[str, float, float, float, float], ...]  # (hex, alpha, cx, cy, radius)

    # Floating Glass Chrome (58-48% frost)
    chrome_top: str
    chrome_bottom: str

    # Side Inspector / Elevated Panel Glass (62-52% frost)
    panel_top: str
    panel_bottom: str

    # Subtle Card / Thumbnail Tile Glass (54-40% Light / 38-28% Dark)
    card_top: str
    card_bottom: str
    card_hover_top: str
    card_hover_bottom: str

    # Neutral White Specular Rim Stops (zero saturated colored strokes on glass)
    rim_top: str
    rim_mid: str
    rim_bottom: str

    # Subtle inner divider (neutral)
    divider: str

    # High-Contrast Ink (WCAG AA+)
    ink_primary: str
    ink_secondary: str
    ink_subtle: str

    # Semantic Accents
    accent: str
    accent_hover: str
    accent_soft_bg: str
    accent_text: str

    # Classification Badges (high contrast, refined)
    badge_color_bg: str
    badge_color_fg: str
    badge_bw_bg: str
    badge_bw_fg: str
    badge_paired_bg: str
    badge_paired_fg: str
    badge_manual_bg: str
    badge_manual_fg: str

    # Success / Danger
    success_fg: str
    danger_fg: str

    # Interactive surface fills (squarish buttons/segments inside glass)
    btn_bg: str
    btn_hover: str
    btn_pressed: str
    btn_border: str
    btn_active_bg: str
    btn_active_fg: str

    # Slider track & ticks
    track_bg: str
    tick_color: str
    tick_default_color: str
    handle_bg: str
    handle_border: str


LIGHT_PALETTE = GlassPalette(
    mode="light",
    canvas_base="#DCE8FC",
    orb_colors=(
        ("#72B4FF", 0.36, 0.14, 0.18, 0.44),
        ("#A896FF", 0.30, 0.84, 0.16, 0.42),
        ("#FF9EC4", 0.26, 0.78, 0.84, 0.44),
        ("#76E4F7", 0.28, 0.22, 0.86, 0.42),
    ),
    chrome_top="#9EF7FAFF",      # ~62% translucent frost
    chrome_bottom="#80EDF4FF",   # ~50% translucent frost
    panel_top="#A8F7FAFF",       # ~66% for readable controls/inspector
    panel_bottom="#8AEFF5FF",    # ~54%
    card_top="#96FFFFFF",        # ~59%
    card_bottom="#70F2F6FF",     # ~44%
    card_hover_top="#B8FFFFFF",
    card_hover_bottom="#94F2F6FF",
    rim_top="#F2FFFFFF",         # 95% white specular top edge
    rim_mid="#66FFFFFF",         # 40% white sides
    rim_bottom="#8CFFFFFF",      # 55% white bottom bounce
    divider="rgba(15, 23, 42, 0.10)",
    ink_primary="#0F172A",
    ink_secondary="#334155",
    ink_subtle="#475569",
    accent="#1D4ED8",
    accent_hover="#1E40AF",
    accent_soft_bg="rgba(29, 78, 216, 0.12)",
    accent_text="#FFFFFF",
    badge_color_bg="#E11D48",
    badge_color_fg="#FFFFFF",
    badge_bw_bg="#334155",
    badge_bw_fg="#F8FAFC",
    badge_paired_bg="#D97706",
    badge_paired_fg="#FFFFFF",
    badge_manual_bg="#7C3AED",
    badge_manual_fg="#FFFFFF",
    success_fg="#15803D",
    danger_fg="#BE123C",
    btn_bg="rgba(255, 255, 255, 0.56)",
    btn_hover="rgba(255, 255, 255, 0.78)",
    btn_pressed="rgba(226, 232, 240, 0.85)",
    btn_border="rgba(255, 255, 255, 0.72)",
    btn_active_bg="rgba(255, 255, 255, 0.86)",
    btn_active_fg="#0F172A",
    track_bg="rgba(15, 23, 42, 0.14)",
    tick_color="rgba(15, 23, 42, 0.30)",
    tick_default_color="#1D4ED8",
    handle_bg="#FFFFFF",
    handle_border="#1D4ED8",
)


DARK_PALETTE = GlassPalette(
    mode="dark",
    canvas_base="#060912",
    orb_colors=(
        ("#2563EB", 0.28, 0.14, 0.18, 0.46),
        ("#6D28D9", 0.24, 0.84, 0.18, 0.44),
        ("#BE185D", 0.19, 0.80, 0.86, 0.42),
        ("#0891B2", 0.20, 0.20, 0.84, 0.44),
    ),
    chrome_top="#9E131C2E",      # ~62% smoked frost
    chrome_bottom="#7D0B111E",   # ~49%
    panel_top="#AD131C2E",       # ~68% for high-legibility controls
    panel_bottom="#8C0B111E",    # ~55%
    card_top="#6E161F32",        # ~43%
    card_bottom="#520E1422",     # ~32%
    card_hover_top="#8C1D2840",
    card_hover_bottom="#6E131B2E",
    rim_top="#52FFFFFF",         # 32% white top edge
    rim_mid="#1CFFFFFF",         # 11% white sides
    rim_bottom="#30FFFFFF",      # 19% white bottom bounce
    divider="rgba(248, 250, 252, 0.11)",
    ink_primary="#F8FAFC",
    ink_secondary="#CBD5E1",
    ink_subtle="#94A3B8",
    accent="#3B82F6",
    accent_hover="#60A5FA",
    accent_soft_bg="rgba(59, 130, 246, 0.22)",
    accent_text="#FFFFFF",
    badge_color_bg="#FB7185",
    badge_color_fg="#0F172A",
    badge_bw_bg="#475569",
    badge_bw_fg="#F8FAFC",
    badge_paired_bg="#F59E0B",
    badge_paired_fg="#0F172A",
    badge_manual_bg="#A78BFA",
    badge_manual_fg="#0F172A",
    success_fg="#4ADE80",
    danger_fg="#FB7185",
    btn_bg="rgba(255, 255, 255, 0.10)",
    btn_hover="rgba(255, 255, 255, 0.17)",
    btn_pressed="rgba(255, 255, 255, 0.23)",
    btn_border="rgba(255, 255, 255, 0.18)",
    btn_active_bg="rgba(255, 255, 255, 0.22)",
    btn_active_fg="#F8FAFC",
    track_bg="rgba(248, 250, 252, 0.18)",
    tick_color="rgba(248, 250, 252, 0.34)",
    tick_default_color="#60A5FA",
    handle_bg="#F8FAFC",
    handle_border="#60A5FA",
)


def get_palette(mode: str) -> GlassPalette:
    return DARK_PALETTE if mode == "dark" else LIGHT_PALETTE


def build_stylesheet(p: GlassPalette) -> str:
    """Build crisp, desktop-squarish (4-8px radius) Liquid Glass Qt stylesheet."""
    scroll_handle = "rgba(15, 23, 42, 0.24)" if p.mode == "light" else "rgba(248, 250, 252, 0.22)"
    scroll_hover = "rgba(15, 23, 42, 0.42)" if p.mode == "light" else "rgba(248, 250, 252, 0.38)"
    check_bg = "rgba(255, 255, 255, 0.72)" if p.mode == "light" else "rgba(255, 255, 255, 0.12)"
    check_border = "rgba(15, 23, 42, 0.30)" if p.mode == "light" else "rgba(248, 250, 252, 0.34)"
    tooltip_bg = "rgba(15, 23, 42, 0.94)" if p.mode == "light" else "rgba(248, 250, 252, 0.96)"
    tooltip_fg = "#F8FAFC" if p.mode == "light" else "#0F172A"

    return f"""
    QWidget {{
        font-family: "Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", Arial, sans-serif;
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
        color: {p.ink_primary};
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.4px;
    }}

    QLabel[role="title"] {{
        color: {p.ink_primary};
        font-size: 15px;
        font-weight: 700;
    }}

    QLabel[role="heroTitle"] {{
        color: {p.ink_primary};
        font-size: 22px;
        font-weight: 700;
    }}

    QPushButton {{
        background-color: {p.btn_bg};
        color: {p.ink_primary};
        border: 1px solid {p.btn_border};
        border-radius: 6px;
        padding: 6px 12px;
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
        background-color: {p.accent};
        color: {p.accent_text};
        border: 1px solid rgba(255, 255, 255, 0.24);
        border-radius: 6px;
        padding: 7px 15px;
        font-weight: 700;
    }}

    QPushButton[variant="primary"]:hover {{
        background-color: {p.accent_hover};
    }}

    QPushButton[variant="primary"]:disabled {{
        background-color: {p.divider};
        color: {p.ink_subtle};
        border: 1px solid transparent;
    }}

    QPushButton[variant="danger"] {{
        background-color: rgba(225, 29, 72, 0.14);
        color: {p.danger_fg};
        border: 1px solid rgba(225, 29, 72, 0.30);
    }}

    QPushButton[variant="danger"]:hover {{
        background-color: rgba(225, 29, 72, 0.22);
    }}

    QPushButton[variant="tab"] {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 5px;
        padding: 5px 10px;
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
        padding: 5px 8px;
        color: {p.ink_secondary};
        font-weight: 600;
        font-size: 12px;
    }}

    QPushButton[variant="segment"]:hover {{
        background-color: {p.btn_bg};
        color: {p.ink_primary};
    }}

    QPushButton[variant="segment"][active="true"] {{
        background-color: {p.accent};
        color: {p.accent_text};
        border: 1px solid rgba(255, 255, 255, 0.22);
        font-weight: 700;
    }}

    QPushButton[variant="icon"] {{
        padding: 5px 8px;
        min-width: 28px;
        min-height: 22px;
    }}

    QCheckBox {{
        spacing: 8px;
        color: {p.ink_primary};
        font-weight: 600;
        background: transparent;
    }}

    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 4px;
        border: 1.5px solid {check_border};
        background-color: {check_bg};
    }}

    QCheckBox::indicator:checked {{
        background-color: {p.accent};
        border-color: {p.accent};
    }}

    QProgressBar {{
        border: 1px solid {p.btn_border};
        border-radius: 4px;
        background-color: {p.track_bg};
        height: 8px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: {p.accent};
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
        width: 8px;
        margin: 4px 1px 4px 1px;
    }}

    QScrollBar::handle:vertical {{
        background: {scroll_handle};
        border-radius: 4px;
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
        selection-background-color: {p.accent};
        selection-color: {p.accent_text};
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
