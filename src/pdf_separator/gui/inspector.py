"""Right-hand Live Page Inspector + Presets + Stepped Parameter Controls inside Liquid Glass."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from pdf_separator.engine import PageClassification
from pdf_separator.gui.controls import GlassCheckBox, SegmentedPresetBar, SteppedParameterSlider
from pdf_separator.gui.glass import GlassPanel
from pdf_separator.gui.icons import make_glyph_icon
from pdf_separator.gui.theme import GlassPalette
from pdf_separator.presets import (
    CHROMA_STEPS,
    FRACTION_STEPS,
    PRESET_BY_KEY,
    PRESETS,
    SATURATION_STEPS,
    DetectionSettings,
    match_preset_key,
)


def _fmt_sat(v: int | float) -> str:
    return f"{int(round(float(v) * 100))}%"


def _lvl_sat(v: int | float) -> str:
    f = float(v)
    if f <= 0.16:
        return "Very sensitive"
    if f <= 0.30:
        return "Balanced"
    if f <= 0.50:
        return "Strict"
    return "Vivid only"


def _fmt_chroma(v: int | float) -> str:
    return f"{int(v)}"


def _lvl_chroma(v: int | float) -> str:
    iv = int(v)
    if iv <= 12:
        return "Catches faint tint"
    if iv <= 24:
        return "Filters B&W noise"
    if iv <= 40:
        return "Ignores pastels"
    return "Strong ink only"


def _fmt_frac(v: int | float) -> str:
    pct = float(v) * 100.0
    return f"{pct:.2f}%"


def _lvl_frac(v: int | float) -> str:
    f = float(v)
    if f <= 0.0004:
        return "Catches links"
    if f <= 0.0015:
        return "Balanced"
    if f <= 0.0040:
        return "Skips small logos"
    return "Large graphics"


class InspectorPanel(GlassPanel):
    """Squarish frosted glass side panel combining Live Page Preview + Stepped Controls."""

    settingsChanged = Signal(object)  # DetectionSettings
    doubleSidedChanged = Signal(bool)
    highlightPixelsToggled = Signal(bool)
    overrideRequested = Signal(int, object)  # page_index, True | False | None

    def __init__(self, palette: GlassPalette, parent: QWidget | None = None) -> None:
        super().__init__(palette, role="panel", radius=8, parent=parent)
        self._palette = palette
        self._current_page_index: int | None = None
        self._current_pixmap: QPixmap | None = None
        self._updating_programmatically = False

        self.setMinimumWidth(374)
        self.setMaximumWidth(416)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        body = QWidget()
        body.setMinimumWidth(0)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(13, 10, 15, 12)
        layout.setSpacing(7)
        scroll.setWidget(body)

        # ── 1. LIVE PAGE INSPECTOR ──────────────────────────────────────────
        insp_hdr = QHBoxLayout()
        insp_hdr.setSpacing(6)
        self._lbl_insp_title = QLabel("PAGE INSPECTOR")
        self._lbl_insp_title.setProperty("role", "sectionTitle")
        insp_hdr.addWidget(self._lbl_insp_title)
        insp_hdr.addStretch(1)
        self._lbl_page_badge = QLabel("No page")
        self._lbl_page_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        insp_hdr.addWidget(self._lbl_page_badge)
        layout.addLayout(insp_hdr)

        self._preview_frame = QFrame()
        self._preview_frame.setMinimumHeight(154)
        self._preview_frame.setMaximumHeight(178)
        pf_lay = QVBoxLayout(self._preview_frame)
        pf_lay.setContentsMargins(6, 6, 6, 6)
        self._lbl_preview = QLabel("Click any page thumbnail\nto inspect detected color pixels")
        self._lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_preview.setProperty("role", "secondary")
        pf_lay.addWidget(self._lbl_preview)
        layout.addWidget(self._preview_frame)

        # Color-Pixel Heatmap Toggle + Page Metrics
        self._chk_highlight = GlassCheckBox("Highlight detected color pixels", palette)
        self._chk_highlight.setToolTip(
            "Dims grayscale areas and highlights pixels exceeding your current thresholds in crimson"
        )
        self._chk_highlight.toggled.connect(self.highlightPixelsToggled.emit)
        layout.addWidget(self._chk_highlight)

        self._lbl_metrics = QLabel("Color area: —   •   Peak chroma: —")
        self._lbl_metrics.setProperty("role", "subtle")
        self._lbl_metrics.setWordWrap(True)
        layout.addWidget(self._lbl_metrics)

        # Quick Manual Override Row (Color / B&W / Auto)
        ov_row = QHBoxLayout()
        ov_row.setSpacing(5)
        self._btn_force_color = QPushButton("Force Color")
        self._btn_force_bw = QPushButton("Force B&&W")
        self._btn_force_auto = QPushButton("Auto")
        for b in (self._btn_force_color, self._btn_force_bw, self._btn_force_auto):
            b.setProperty("variant", "tab")
            b.setEnabled(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            ov_row.addWidget(b, 1)
        self._btn_force_color.clicked.connect(lambda: self._emit_override(True))
        self._btn_force_bw.clicked.connect(lambda: self._emit_override(False))
        self._btn_force_auto.clicked.connect(lambda: self._emit_override(None))
        layout.addLayout(ov_row)

        layout.addWidget(self._make_divider())

        # ── 2. PRINT LAYOUT (2-SIDED DUPLEX) ────────────────────────────────
        self._chk_duplex = GlassCheckBox("2-Sided Printing Mode (Duplex)", palette)
        self._chk_duplex.setChecked(True)
        self._chk_duplex.toggled.connect(self.doubleSidedChanged.emit)
        layout.addWidget(self._chk_duplex)

        lbl_duplex_help = QLabel(
            "Keeps the front and back of the same physical sheet together in the Color batch."
        )
        lbl_duplex_help.setProperty("role", "subtle")
        lbl_duplex_help.setWordWrap(True)
        layout.addWidget(lbl_duplex_help)

        layout.addWidget(self._make_divider())

        # ── 3. SENSITIVITY PRESETS ──────────────────────────────────────────
        sens_hdr = QHBoxLayout()
        lbl_sens = QLabel("COLOR DETECTION SENSITIVITY")
        lbl_sens.setProperty("role", "sectionTitle")
        sens_hdr.addWidget(lbl_sens)
        sens_hdr.addStretch(1)

        self._btn_reset = QPushButton("Reset")
        self._btn_reset.setProperty("variant", "icon")
        self._btn_reset.setToolTip("Reset thresholds to Balanced defaults")
        self._btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_reset.clicked.connect(self.reset_defaults)
        sens_hdr.addWidget(self._btn_reset)
        layout.addLayout(sens_hdr)

        preset_items = [(p.key, p.label, p.short_desc) for p in PRESETS] + [
            ("custom", "Custom", "Modified fine-tune threshold values")
        ]
        self._preset_bar = SegmentedPresetBar(palette, preset_items)
        self._preset_bar.presetSelected.connect(self._on_preset_selected)
        layout.addWidget(self._preset_bar)

        self._lbl_preset_desc = QLabel(PRESET_BY_KEY["balanced"].short_desc)
        self._lbl_preset_desc.setProperty("role", "subtle")
        self._lbl_preset_desc.setWordWrap(True)
        layout.addWidget(self._lbl_preset_desc)

        # ── 4. STEPPED FINE-TUNE PARAMETERS (ALWAYS CLEAR & TACTILE) ────────
        self._btn_toggle_tune = QPushButton("Hide Fine-Tune Parameters")
        self._btn_toggle_tune.setProperty("variant", "tab")
        self._btn_toggle_tune.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_toggle_tune.clicked.connect(self._toggle_tune_drawer)
        layout.addWidget(self._btn_toggle_tune)

        self._tune_container = QWidget()
        tune_lay = QVBoxLayout(self._tune_container)
        tune_lay.setContentsMargins(2, 2, 2, 2)
        tune_lay.setSpacing(6)

        defaults = PRESET_BY_KEY["balanced"].settings

        self._slider_sat = SteppedParameterSlider(
            palette,
            title="Color Vividness (Saturation)",
            helper_text="Lower catches pale highlights & tints; higher requires vivid colors.",
            steps=SATURATION_STEPS,
            default_value=defaults.saturation_threshold,
            value_formatter=_fmt_sat,
            level_formatter=_lvl_sat,
            anchor_indices=(0, 2, 4, 7, 11),
        )
        self._slider_sat.valueChanged.connect(self._on_slider_changed)
        tune_lay.addWidget(self._slider_sat)

        self._slider_chroma = SteppedParameterSlider(
            palette,
            title="Noise Floor (Min RGB Chroma)",
            helper_text="Ignores near-black JPEG text fringes and warm off-white paper scans.",
            steps=CHROMA_STEPS,
            default_value=defaults.min_chroma,
            value_formatter=_fmt_chroma,
            level_formatter=_lvl_chroma,
            anchor_indices=(0, 3, 7, 11),
        )
        self._slider_chroma.valueChanged.connect(self._on_slider_changed)
        tune_lay.addWidget(self._slider_chroma)

        self._slider_frac = SteppedParameterSlider(
            palette,
            title="Minimum Color Area (% of Page)",
            helper_text="Lower catches tiny blue hyperlinks; higher skips small corner logos.",
            steps=FRACTION_STEPS,
            default_value=defaults.color_fraction_threshold,
            value_formatter=_fmt_frac,
            level_formatter=_lvl_frac,
            anchor_indices=(0, 4, 7, 11),
        )
        self._slider_frac.valueChanged.connect(self._on_slider_changed)
        tune_lay.addWidget(self._slider_frac)

        layout.addWidget(self._tune_container)
        layout.addStretch(1)

        self._apply_local_styles()

    def _make_divider(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setProperty("isDivider", True)
        return line

    def _apply_local_styles(self) -> None:
        p = self._palette
        frame_bg = "rgba(0, 0, 0, 0.05)" if p.mode == "light" else "rgba(0, 0, 0, 0.36)"
        self._preview_frame.setStyleSheet(
            f"QFrame {{ background-color: {frame_bg};"
            f"border: 1px solid {p.divider}; border-radius: 6px; }}"
        )
        self._btn_reset.setIcon(make_glyph_icon("reset", p.ink_primary, 15))
        for div in self.findChildren(QFrame):
            if div.property("isDivider"):
                div.setStyleSheet(f"background-color: {p.divider}; border: none;")
        self._style_page_badge(None)

    def _style_page_badge(self, cls: PageClassification | None) -> None:
        p = self._palette
        if cls is None:
            self._lbl_page_badge.setText("No page")
            self._lbl_page_badge.setStyleSheet(
                f"background-color: {p.track_bg}; color: {p.ink_subtle};"
                f"border: 1px solid {p.divider};"
                "border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 700;"
            )
            return

        kind = cls.badge_kind
        if kind in ("color", "manual_color"):
            bg, fg = p.badge_color_bg, p.badge_color_fg
            label = f"Page {cls.page_index + 1} · COLOR"
        elif kind == "paired":
            bg, fg = p.badge_paired_bg, p.badge_paired_fg
            label = f"Page {cls.page_index + 1} · PAIRED"
        else:
            bg, fg = p.badge_bw_bg, p.badge_bw_fg
            label = f"Page {cls.page_index + 1} · B&W"

        self._lbl_page_badge.setText(label)
        self._lbl_page_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg};"
            f"border: 1px solid {p.divider};"
            "border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 700;"
        )

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        super().set_palette_tokens(palette)
        self._palette = palette
        self._chk_highlight.set_palette_tokens(palette)
        self._chk_duplex.set_palette_tokens(palette)
        self._preset_bar.set_palette_tokens(palette)
        self._slider_sat.set_palette_tokens(palette)
        self._slider_chroma.set_palette_tokens(palette)
        self._slider_frac.set_palette_tokens(palette)
        self._apply_local_styles()

    @property
    def current_settings(self) -> DetectionSettings:
        return DetectionSettings(
            saturation_threshold=float(self._slider_sat.value),
            min_chroma=int(self._slider_chroma.value),
            color_fraction_threshold=float(self._slider_frac.value),
        )

    @property
    def highlight_enabled(self) -> bool:
        return self._chk_highlight.isChecked()

    @property
    def is_double_sided(self) -> bool:
        return self._chk_duplex.isChecked()

    def set_settings(self, settings: DetectionSettings, emit: bool = False) -> None:
        self._updating_programmatically = True
        try:
            self._slider_sat.set_value(settings.saturation_threshold, emit=False)
            self._slider_chroma.set_value(settings.min_chroma, emit=False)
            self._slider_frac.set_value(settings.color_fraction_threshold, emit=False)
            key = match_preset_key(self.current_settings)
            self._preset_bar.set_active(key)
            if key in PRESET_BY_KEY:
                self._lbl_preset_desc.setText(PRESET_BY_KEY[key].short_desc)
            else:
                self._lbl_preset_desc.setText(
                    "Custom threshold combination (all pages update instantaneously)."
                )
        finally:
            self._updating_programmatically = False
        if emit:
            self.settingsChanged.emit(self.current_settings)

    def reset_defaults(self) -> None:
        self.set_settings(PRESET_BY_KEY["balanced"].settings, emit=True)

    def set_selected_page(self, cls: PageClassification | None) -> None:
        self._current_page_index = cls.page_index if cls is not None else None
        self._style_page_badge(cls)

        has_page = cls is not None
        for b in (self._btn_force_color, self._btn_force_bw, self._btn_force_auto):
            b.setEnabled(has_page)

        if cls is None:
            self._current_pixmap = None
            self._lbl_preview.setPixmap(QPixmap())
            self._lbl_preview.setText("Click any page thumbnail\nto inspect detected color pixels")
            self._lbl_metrics.setText("Color area: —   •   Peak chroma: —")
            return

        reason = "Auto Color" if cls.raw_is_color else "Auto B&W"
        if cls.override is True:
            reason = "Manual Override → Color"
        elif cls.override is False:
            reason = "Manual Override → B&W"
        elif cls.paired_with is not None and not cls.raw_is_color:
            reason = f"Duplex-paired with Page {cls.paired_with + 1}"

        self._lbl_metrics.setText(
            f"Color area: {cls.color_fraction * 100:.2f}%   •   "
            f"Peak chroma: {cls.peak_chroma}/255\n{reason}"
        )

        # Highlight active override button
        for btn, is_active in (
            (self._btn_force_color, cls.override is True),
            (self._btn_force_bw, cls.override is False),
            (self._btn_force_auto, cls.override is None),
        ):
            btn.setProperty("active", "true" if is_active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def set_preview_png(self, png_bytes: bytes) -> None:
        pix = QPixmap()
        if pix.loadFromData(png_bytes, "PNG"):
            self._current_pixmap = pix
            self._refresh_preview_pixmap()

    def _refresh_preview_pixmap(self) -> None:
        if self._current_pixmap is None or self._current_pixmap.isNull():
            return
        target_w = max(160, self._preview_frame.width() - 14)
        target_h = max(130, self._preview_frame.height() - 14)
        scaled = self._current_pixmap.scaled(
            target_w,
            target_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._lbl_preview.setText("")
        self._lbl_preview.setPixmap(scaled)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_preview_pixmap()

    def _toggle_tune_drawer(self) -> None:
        visible = not self._tune_container.isVisible()
        self._tune_container.setVisible(visible)
        self._btn_toggle_tune.setText(
            "Hide Fine-Tune Parameters" if visible else "Show Fine-Tune Parameters"
        )

    def _on_preset_selected(self, key: str) -> None:
        if key in PRESET_BY_KEY:
            self.set_settings(PRESET_BY_KEY[key].settings, emit=True)

    def _on_slider_changed(self, _val) -> None:
        if self._updating_programmatically:
            return
        cur = self.current_settings
        key = match_preset_key(cur)
        self._preset_bar.set_active(key)
        if key in PRESET_BY_KEY:
            self._lbl_preset_desc.setText(PRESET_BY_KEY[key].short_desc)
        else:
            self._lbl_preset_desc.setText(
                "Custom threshold combination (all pages update instantaneously)."
            )
        self.settingsChanged.emit(cur)

    def _emit_override(self, value: bool | None) -> None:
        if self._current_page_index is not None:
            self.overrideRequested.emit(self._current_page_index, value)
