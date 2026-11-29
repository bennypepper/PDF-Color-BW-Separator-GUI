"""Floating 2-tab Inspector panel (Page | Document) matching pdf-separator-redesign.html."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pdf_separator.engine import ClassificationSummary, PageClassification
from pdf_separator.gui.controls import CleanSliderRow, SegmentedControl, ToggleSwitch
from pdf_separator.gui.glass import FloatingGlass
from pdf_separator.gui.icons import make_glyph_icon
from pdf_separator.gui.theme import ThemeTokens
from pdf_separator.presets import PRESET_BY_KEY, DetectionSettings, match_preset_key


def format_page_status(cls: PageClassification, threshold: float) -> str:
    """Plain-English explanation of why a page is Color, B&W, Paired, or Needs Review."""
    pct = cls.color_fraction * 100.0
    lim = threshold * 100.0
    if cls.paired_with is not None and not cls.raw_is_color:
        extra = (
            " To print this sheet in B&W, set both sides to B&W."
            if cls.override is False
            else ""
        )
        return f"Prints in color to stay on the same sheet as page {cls.paired_with + 1}.{extra}"
    if cls.override is not None:
        return f"You set this page to {'color' if cls.override else 'B&W'}."
    if cls.needs_review:
        return f"Some color found ({pct:.2f}%), below your {lim:.2f}% limit. Check before printing."
    if cls.final_is_color:
        return f"Color. Detected on {pct:.2f}% of this page."
    if pct > 0.0:
        return f"B&W. Color on {pct:.2f}% is below your limit."
    return "B&W. No color detected."


class _LargePreviewLabel(QLabel):
    """Full-width/full-height aspect-preserving paper preview supporting double-click enlarge."""

    doubleClicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._source: QPixmap | None = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Double-click or press Space to enlarge")
        self.setMinimumHeight(230)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_preview_pixmap(self, pix: QPixmap | None) -> None:
        self._source = pix
        self._rescale()

    def _rescale(self) -> None:
        if self._source is None or self._source.isNull():
            self.setPixmap(QPixmap())
            self.setText("Select a page to inspect")
            return
        w = max(140, self.width() - 8)
        h = max(180, self.height() - 8)
        scaled = self._source.scaled(
            w,
            h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setText("")
        self.setPixmap(scaled)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rescale()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.doubleClicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class _ResizeGrip(QWidget):
    """Subtle left-edge resize handle for dragging the floating Inspector width (300..480px)."""

    widthRequested = Signal(int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._dragging = False
        self._start_global_x = 0
        self._start_width = 348
        self.setFixedWidth(8)
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setToolTip("Drag to resize inspector")

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._start_global_x = int(event.globalPosition().x())
            self._start_width = self.parentWidget().width()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            dx = self._start_global_x - int(event.globalPosition().x())
            self.widthRequested.emit(max(300, min(480, self._start_width + dx)))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)


class InspectorPanel(FloatingGlass):
    """Floating right-hand glass Inspector split cleanly into Page and Document tabs."""

    settingsChanged = Signal(object)  # DetectionSettings
    doubleSidedChanged = Signal(bool)
    highlightPixelsToggled = Signal(bool)
    overrideRequested = Signal(int, object)  # (page_index, True | False | None)
    stepPageRequested = Signal(int)  # -1 or +1
    enlargeRequested = Signal()
    widthResizeRequested = Signal(int)

    def __init__(self, tokens: ThemeTokens, parent: QWidget | None = None) -> None:
        super().__init__(tokens, role="inspector", radius=18, parent=parent)
        self._tokens = tokens
        self._current_page_index: int | None = None
        self._updating = False

        # Left-edge resize handle
        self._grip = _ResizeGrip(self)
        self._grip.widthRequested.connect(self.widthResizeRequested.emit)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Fixed top segmented tab bar (never scrolls out of view)
        head = QWidget()
        head_lay = QHBoxLayout(head)
        head_lay.setContentsMargins(16, 12, 16, 8)
        self._tabs = SegmentedControl(tokens, [("page", "Page"), ("doc", "Document")])
        self._tabs.changed.connect(self._on_tab_changed)
        head_lay.addWidget(self._tabs)
        root.addWidget(head)

        # Body stack: Page tab | Document tab
        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)

        self._build_page_tab()
        self._build_doc_tab()
        self._apply_local_styles()

    def _build_page_tab(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        page_w = QWidget()
        lay = QVBoxLayout(page_w)
        lay.setContentsMargins(16, 4, 16, 16)
        lay.setSpacing(11)

        # Page title + plain-English status sentence
        hdr_col = QVBoxLayout()
        hdr_col.setSpacing(2)
        self._lbl_page_title = QLabel("Page 1")
        self._lbl_page_title.setProperty("role", "h2")
        self._lbl_page_status = QLabel("Select a page to inspect.")
        self._lbl_page_status.setProperty("role", "note")
        self._lbl_page_status.setWordWrap(True)
        hdr_col.addWidget(self._lbl_page_title)
        hdr_col.addWidget(self._lbl_page_status)
        lay.addLayout(hdr_col)

        # LARGE page preview (fills inspector width & remaining height)
        self._preview = _LargePreviewLabel()
        self._preview.doubleClicked.connect(self.enlargeRequested.emit)
        lay.addWidget(self._preview, 1)

        # Highlight color switch right below preview
        hl_row = QHBoxLayout()
        hl_lbl = QLabel("Highlight color")
        self._sw_highlight = ToggleSwitch(self._tokens)
        self._sw_highlight.toggled.connect(self.highlightPixelsToggled.emit)
        hl_row.addWidget(hl_lbl)
        hl_row.addStretch(1)
        hl_row.addWidget(self._sw_highlight)
        lay.addLayout(hl_row)

        # Stepper + Enlarge row
        nav_row = QHBoxLayout()
        nav_row.setSpacing(8)
        self._btn_prev = QPushButton("‹")
        self._btn_prev.setProperty("variant", "quiet")
        self._btn_prev.setToolTip("Previous page")
        self._btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_prev.clicked.connect(lambda: self.stepPageRequested.emit(-1))

        self._btn_enlarge = QPushButton("Enlarge")
        self._btn_enlarge.setProperty("variant", "quiet")
        self._btn_enlarge.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_enlarge.clicked.connect(self.enlargeRequested.emit)

        self._btn_next = QPushButton("›")
        self._btn_next.setProperty("variant", "quiet")
        self._btn_next.setToolTip("Next page")
        self._btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_next.clicked.connect(lambda: self.stepPageRequested.emit(1))

        nav_row.addWidget(self._btn_prev)
        nav_row.addStretch(1)
        nav_row.addWidget(self._btn_enlarge)
        nav_row.addStretch(1)
        nav_row.addWidget(self._btn_next)
        lay.addLayout(nav_row)

        # Unified "Print this page as" segmented override (Auto | Color | B&W)
        ov_col = QVBoxLayout()
        ov_col.setSpacing(6)
        ov_lbl = QLabel("Print this page as")
        ov_lbl.setProperty("role", "h3")
        self._seg_override = SegmentedControl(
            self._tokens,
            [("auto", "Auto"), ("color", "Color"), ("bw", "B&&W")],
        )
        self._seg_override.changed.connect(self._on_override_changed)
        ov_col.addWidget(ov_lbl)
        ov_col.addWidget(self._seg_override)
        lay.addLayout(ov_col)

        # Collapsed "Advanced details" disclosure (chroma/area diagnostics out of the way)
        self._btn_diag = QPushButton("Advanced details")
        self._btn_diag.setProperty("variant", "disclose")
        self._btn_diag.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_diag.clicked.connect(self._toggle_diag)
        lay.addWidget(self._btn_diag)

        self._lbl_diag = QLabel("")
        self._lbl_diag.setProperty("role", "note")
        self._lbl_diag.setWordWrap(True)
        self._lbl_diag.setVisible(False)
        lay.addWidget(self._lbl_diag)

        scroll.setWidget(page_w)
        self._stack.addWidget(scroll)

    def _build_doc_tab(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        doc_w = QWidget()
        lay = QVBoxLayout(doc_w)
        lay.setContentsMargins(16, 4, 16, 16)
        lay.setSpacing(11)

        # Printing section
        lbl_print = QLabel("Printing")
        lbl_print.setProperty("role", "h2")
        lay.addWidget(lbl_print)

        dup_row = QHBoxLayout()
        dup_lbl = QLabel("Two-sided printing")
        self._sw_duplex = ToggleSwitch(self._tokens)
        self._sw_duplex.setChecked(True)
        self._sw_duplex.toggled.connect(self.doubleSidedChanged.emit)
        dup_row.addWidget(dup_lbl)
        dup_row.addStretch(1)
        dup_row.addWidget(self._sw_duplex)
        lay.addLayout(dup_row)

        dup_note = QLabel(
            "Keeps both sides of a sheet in the same file. "
            "If one side has color, both go in the color file."
        )
        dup_note.setProperty("role", "note")
        dup_note.setWordWrap(True)
        lay.addWidget(dup_note)

        self._doc_divider = QFrame()
        self._doc_divider.setFrameShape(QFrame.Shape.HLine)
        self._doc_divider.setFixedHeight(1)
        lay.addWidget(self._doc_divider)

        # Color Detection section
        det_row = QHBoxLayout()
        lbl_det = QLabel("Color Detection")
        lbl_det.setProperty("role", "h2")
        self._btn_reset = QPushButton("Reset")
        self._btn_reset.setProperty("variant", "link")
        self._btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_reset.setVisible(False)
        self._btn_reset.clicked.connect(self.reset_defaults)
        det_row.addWidget(lbl_det)
        det_row.addStretch(1)
        det_row.addWidget(self._btn_reset)
        lay.addLayout(det_row)

        self._seg_presets = SegmentedControl(
            self._tokens,
            [("low", "Low"), ("balanced", "Balanced"), ("high", "High")],
        )
        self._seg_presets.set_active("balanced")
        self._seg_presets.changed.connect(self._on_preset_selected)
        lay.addWidget(self._seg_presets)

        self._lbl_preset_note = QLabel(PRESET_BY_KEY["balanced"].short_desc)
        self._lbl_preset_note.setProperty("role", "note")
        self._lbl_preset_note.setWordWrap(True)
        lay.addWidget(self._lbl_preset_note)

        self._lbl_result = QLabel("")
        self._lbl_result.setStyleSheet("font-weight: 600;")
        lay.addWidget(self._lbl_result)

        # Collapsed "Advanced" disclosure with 3 clean sliders
        self._btn_adv = QPushButton("Advanced")
        self._btn_adv.setProperty("variant", "disclose")
        self._btn_adv.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_adv.clicked.connect(self._toggle_adv)
        lay.addWidget(self._btn_adv)

        self._adv_box = QWidget()
        adv_lay = QVBoxLayout(self._adv_box)
        adv_lay.setContentsMargins(0, 2, 0, 0)
        adv_lay.setSpacing(10)

        defaults = PRESET_BY_KEY["balanced"].settings
        self._sl_area = CleanSliderRow(
            self._tokens,
            title="Minimum color area",
            note="Higher ignores small color details.",
            minimum=1,
            maximum=150,
            value=int(round(defaults.color_fraction_threshold * 10000)),
            formatter=lambda v: f"{v / 100.0:.2f}%",
        )
        self._sl_area.valueChanged.connect(self._on_slider_changed)
        adv_lay.addWidget(self._sl_area)

        self._sl_sat = CleanSliderRow(
            self._tokens,
            title="Minimum saturation",
            note="Higher ignores pale colors.",
            minimum=6,
            maximum=80,
            value=int(round(defaults.saturation_threshold * 100)),
            formatter=lambda v: f"{v}%",
        )
        self._sl_sat.valueChanged.connect(self._on_slider_changed)
        adv_lay.addWidget(self._sl_sat)

        self._sl_faint = CleanSliderRow(
            self._tokens,
            title="Ignore faint color",
            note="Higher ignores scan noise and text fringes.",
            minimum=8,
            maximum=68,
            value=defaults.min_chroma,
            formatter=lambda v: str(v),
        )
        self._sl_faint.valueChanged.connect(self._on_slider_changed)
        adv_lay.addWidget(self._sl_faint)

        self._adv_box.setVisible(False)
        lay.addWidget(self._adv_box)
        lay.addStretch(1)

        scroll.setWidget(doc_w)
        self._stack.addWidget(scroll)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._grip.setGeometry(0, 18, 8, max(20, self.height() - 36))
        self._grip.raise_()

    def _apply_local_styles(self) -> None:
        t = self._tokens
        self._doc_divider.setStyleSheet(f"background-color: {t.line}; border: none;")
        self._update_disclosure_icons()

    def _update_disclosure_icons(self) -> None:
        c = self._tokens.text2
        self._btn_diag.setIcon(
            make_glyph_icon("chev_down" if self._lbl_diag.isVisible() else "chev_right", c, 15)
        )
        self._btn_adv.setIcon(
            make_glyph_icon("chev_down" if self._adv_box.isVisible() else "chev_right", c, 15)
        )

    def set_tokens(self, tokens: ThemeTokens) -> None:
        super().set_tokens(tokens)
        self._tokens = tokens
        self._tabs.set_tokens(tokens)
        self._seg_override.set_tokens(tokens)
        self._seg_presets.set_tokens(tokens)
        self._sw_highlight.set_tokens(tokens)
        self._sw_duplex.set_tokens(tokens)
        self._sl_area.set_tokens(tokens)
        self._sl_sat.set_tokens(tokens)
        self._sl_faint.set_tokens(tokens)
        self._apply_local_styles()

    def show_tab(self, tab_key: str) -> None:
        self._tabs.set_active(tab_key)
        self._stack.setCurrentIndex(0 if tab_key == "page" else 1)

    @property
    def current_settings(self) -> DetectionSettings:
        return DetectionSettings(
            saturation_threshold=round(self._sl_sat.value / 100.0, 2),
            min_chroma=int(self._sl_faint.value),
            color_fraction_threshold=round(self._sl_area.value / 10000.0, 5),
        )

    @property
    def highlight_enabled(self) -> bool:
        return self._sw_highlight.isChecked()

    @property
    def is_double_sided(self) -> bool:
        return self._sw_duplex.isChecked()

    def set_settings(self, settings: DetectionSettings, *, emit: bool = False) -> None:
        self._updating = True
        try:
            self._sl_area.set_value(int(round(settings.color_fraction_threshold * 10000)))
            self._sl_sat.set_value(int(round(settings.saturation_threshold * 100)))
            self._sl_faint.set_value(int(settings.min_chroma))
            self._sync_preset_ui(match_preset_key(self.current_settings))
        finally:
            self._updating = False
        if emit:
            self.settingsChanged.emit(self.current_settings)

    def _sync_preset_ui(self, key: str) -> None:
        items = [("low", "Low"), ("balanced", "Balanced"), ("high", "High")]
        if key == "custom":
            items.append(("custom", "Custom"))
        self._seg_presets.set_items(items, active_key=key)
        self._lbl_preset_note.setText(
            PRESET_BY_KEY[key].short_desc if key in PRESET_BY_KEY else "Uses your advanced values."
        )
        self._btn_reset.setVisible(key != "balanced")

    def reset_defaults(self) -> None:
        self.set_settings(PRESET_BY_KEY["balanced"].settings, emit=True)

    def update_summary(self, summary: ClassificationSummary) -> None:
        self._lbl_result.setText(
            f"Result: {len(summary.color_pages)} color pages, {len(summary.bw_pages)} B&W pages"
        )

    def set_selected_page(self, cls: PageClassification | None) -> None:
        self._current_page_index = cls.page_index if cls is not None else None
        if cls is None:
            self._lbl_page_title.setText("No page")
            self._lbl_page_status.setText("Select a page to inspect.")
            self._preview.set_preview_pixmap(None)
            self._lbl_diag.setText("")
            return

        self._lbl_page_title.setText(f"Page {cls.page_index + 1}")
        self._lbl_page_status.setText(
            format_page_status(cls, self.current_settings.color_fraction_threshold)
        )
        ov_key = "auto" if cls.override is None else ("color" if cls.override else "bw")
        self._seg_override.set_active(ov_key)
        self._lbl_diag.setText(
            f"Color area: {cls.color_fraction * 100:.2f}%. Peak chroma: {cls.peak_chroma} of 255."
        )

    def set_preview_png(self, png_bytes: bytes) -> None:
        pix = QPixmap()
        if pix.loadFromData(png_bytes, "PNG"):
            self._preview.set_preview_pixmap(pix)

    def _on_tab_changed(self, key: str) -> None:
        self._stack.setCurrentIndex(0 if key == "page" else 1)

    def _on_override_changed(self, key: str) -> None:
        if self._current_page_index is None:
            return
        val: bool | None = None if key == "auto" else (key == "color")
        self.overrideRequested.emit(self._current_page_index, val)

    def _on_preset_selected(self, key: str) -> None:
        if key in PRESET_BY_KEY:
            self.set_settings(PRESET_BY_KEY[key].settings, emit=True)

    def _on_slider_changed(self, _v: int) -> None:
        if self._updating:
            return
        cur = self.current_settings
        self._sync_preset_ui(match_preset_key(cur))
        self.settingsChanged.emit(cur)

    def _toggle_diag(self) -> None:
        self._lbl_diag.setVisible(not self._lbl_diag.isVisible())
        self._update_disclosure_icons()

    def _toggle_adv(self) -> None:
        self._adv_box.setVisible(not self._adv_box.isVisible())
        self._update_disclosure_icons()
