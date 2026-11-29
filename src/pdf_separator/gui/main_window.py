"""Redesigned Desktop Liquid Glass Main Window matching pdf-separator-redesign.html."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QFontMetrics,
    QGuiApplication,
    QKeySequence,
    QPainter,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pdf_separator import __app_name__, __version__
from pdf_separator.engine import (
    AnalysisResult,
    ClassificationSummary,
    ExportResult,
    classify_pages,
    render_page_preview,
)
from pdf_separator.gui.controls import LiquidGlassSlider, SegmentedControl
from pdf_separator.gui.dialogs import (
    AboutDialog,
    ExportDialog,
    GlassPopover,
    LargePreviewDialog,
    SettingsDialog,
)
from pdf_separator.gui.glass import FloatingGlass, TopScrollFade
from pdf_separator.gui.icons import create_app_icon, create_app_icon_pixmap, make_glyph_icon
from pdf_separator.gui.inspector import InspectorPanel
from pdf_separator.gui.page_grid import PageGridArea
from pdf_separator.gui.theme import ThemeTokens, build_stylesheet, get_tokens
from pdf_separator.gui.win_backdrop import (
    apply_native_acrylic_backdrop,
    is_win11_acrylic_supported,
)
from pdf_separator.gui.workers import AnalyzeRunner, ExportRunner, PreviewRunner
from pdf_separator.presets import DetectionSettings


def _find_sample_pdf() -> Path | None:
    candidates = [
        Path.cwd() / "example.pdf",
        Path(__file__).resolve().parents[3] / "example.pdf",
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, Path(meipass) / "example.pdf")
    for p in candidates:
        if p.exists():
            return p
    return None


def _detect_system_theme() -> str:
    app = QApplication.instance()
    if (
        app is not None
        and hasattr(app, "styleHints")
        and app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    ):
        return "dark"
    return "light"


class PDFSeparatorWindow(QMainWindow):
    """Apple-HIG-aligned Desktop Liquid Glass Workbench for PDF Color & B&W Separation."""

    def __init__(self, initial_theme: str = "system") -> None:
        super().__init__()
        self._theme_pref = initial_theme if initial_theme in ("system", "light", "dark") else "system"
        self._glass_tint: float = 0.54
        self._solid_panels: bool = False
        self._native_acrylic_supported: bool = is_win11_acrylic_supported()
        self._acrylic_active: bool = False
        self._inspector_open: bool = True
        self._inspector_width: int = 348
        self._grayscale_default: bool = False

        self._tokens: ThemeTokens = self._resolve_tokens()

        if self._native_acrylic_supported:
            # Required so Windows 11 DWM Acrylic blur shines cleanly through the window!
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.setWindowTitle(__app_name__)
        self.setWindowIcon(create_app_icon())
        self.resize(1260, 820)
        self.setMinimumSize(880, 600)
        self.setAcceptDrops(True)

        # Document & Worker State
        self._analysis: AnalysisResult | None = None
        self._summary: ClassificationSummary | None = None
        self._overrides: dict[int, bool] = {}
        self._selected_page_index: int | None = None
        self._last_export_dir: Path | None = None
        self._preview_req_id = 0

        self._scan_runner: AnalyzeRunner | None = None
        self._export_runner: ExportRunner | None = None
        self._preview_runner: PreviewRunner | None = None
        self._pending_preview_page: int | None = None

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._dispatch_preview_runner)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._hide_toast)

        self._settings_dlg: SettingsDialog | None = None

        self._build_ui()
        self._bind_shortcuts()
        self._apply_tokens()

    def _resolve_tokens(self) -> ThemeTokens:
        eff = _detect_system_theme() if self._theme_pref == "system" else self._theme_pref
        return get_tokens(eff, tint=self._glass_tint, solid=self._solid_panels)

    # ── UI Construction ─────────────────────────────────────────────────────
    def _build_ui(self) -> None:
        self._stage = QWidget()
        self._stage.setObjectName("stage")
        self.setCentralWidget(self._stage)
        stage_lay = QVBoxLayout(self._stage)
        stage_lay.setContentsMargins(0, 0, 0, 0)
        stage_lay.setSpacing(0)

        self._stack = QStackedWidget()
        self._stack.setObjectName("mainStack")
        stage_lay.addWidget(self._stack)

        self._build_home_view()
        self._build_work_view()

        # Floating Progress Capsule (overlays bottom center during scan/export)
        self._prog_capsule = FloatingGlass(self._tokens, role="bar", pill=True, parent=self._stage)
        pc_lay = QHBoxLayout(self._prog_capsule)
        pc_lay.setContentsMargins(16, 8, 12, 8)
        pc_lay.setSpacing(10)
        self._lbl_prog = QLabel("Scanning PDF...")
        self._lbl_prog.setProperty("role", "docMeta")
        self._prog_bar = QProgressBar()
        self._prog_bar.setFixedWidth(180)
        self._prog_bar.setTextVisible(False)
        self._btn_cancel = QPushButton("Cancel")
        self._btn_cancel.setProperty("variant", "quiet")
        self._btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_cancel.clicked.connect(self._cancel_active_task)
        pc_lay.addWidget(self._lbl_prog)
        pc_lay.addWidget(self._prog_bar)
        pc_lay.addWidget(self._btn_cancel)
        self._prog_capsule.setVisible(False)

        # Floating Toast Pill (with optional "Open folder" action after export)
        self._toast_box = QFrame(self._stage)
        t_lay = QHBoxLayout(self._toast_box)
        t_lay.setContentsMargins(16, 7, 12, 7)
        t_lay.setSpacing(10)
        self._lbl_toast = QLabel("")
        self._lbl_toast.setStyleSheet("color: #FFFFFF; font-size: 13px; background: transparent;")
        self._btn_toast_folder = QPushButton("Open folder")
        self._btn_toast_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_toast_folder.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,0.16); color: #FFFFFF;"
            "border: none; border-radius: 12px; padding: 2px 10px; min-height: 24px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(255,255,255,0.26); }"
        )
        self._btn_toast_folder.clicked.connect(self._open_last_export_folder)
        self._btn_toast_folder.setVisible(False)
        t_lay.addWidget(self._lbl_toast)
        t_lay.addWidget(self._btn_toast_folder)
        self._toast_box.setStyleSheet(
            "QFrame { background-color: rgba(18, 20, 24, 0.94); border-radius: 19px; }"
        )
        self._toast_box.setVisible(False)

        # Drag-and-Drop Overlay (perimeter frame + centered frosted card, zero text clash!)
        self._drop_overlay = QFrame(self._stage)
        self._drop_overlay.setObjectName("dropOverlay")
        self._drop_overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        do_lay = QVBoxLayout(self._drop_overlay)
        do_lay.setContentsMargins(24, 24, 24, 24)
        do_lay.addStretch(1)

        self._drop_card = QFrame(self._drop_overlay)
        self._drop_card.setObjectName("dropCard")
        self._drop_card.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        dc_lay = QVBoxLayout(self._drop_card)
        dc_lay.setContentsMargins(32, 24, 32, 24)
        dc_lay.setSpacing(10)

        self._drop_icon = QLabel()
        self._drop_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._drop_icon.setPixmap(create_app_icon_pixmap(54))
        self._drop_icon.setStyleSheet("background: transparent;")
        dc_lay.addWidget(self._drop_icon)

        self._drop_title = QLabel("Drop to open PDF")
        self._drop_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dc_lay.addWidget(self._drop_title)

        self._drop_sub = QLabel("Release to analyze color and B&W pages")
        self._drop_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dc_lay.addWidget(self._drop_sub)

        do_lay.addWidget(self._drop_card, 0, Qt.AlignmentFlag.AlignCenter)
        do_lay.addStretch(1)
        self._drop_overlay.setVisible(False)

        self._stage.installEventFilter(self)

    def _build_home_view(self) -> None:
        """Clean Home screen: zero stale document stats, zero export footer."""
        self._home_page = QWidget()
        self._home_page.setObjectName("homePage")
        h_root = QVBoxLayout(self._home_page)
        h_root.setContentsMargins(16, 12, 16, 24)

        # Quiet top-right More menu button
        top_r = QHBoxLayout()
        top_r.addStretch(1)
        self._btn_home_more = QPushButton()
        self._btn_home_more.setProperty("variant", "icon")
        self._btn_home_more.setToolTip("More options")
        self._btn_home_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_home_more.clicked.connect(lambda: self._open_more_popover(self._btn_home_more))
        top_r.addWidget(self._btn_home_more)
        h_root.addLayout(top_r)

        h_root.addStretch(1)

        center_box = QWidget()
        self._home_center = center_box
        center_box.setMinimumWidth(420)
        center_box.setMaximumWidth(560)
        center_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        c_lay = QVBoxLayout(center_box)
        c_lay.setContentsMargins(12, 8, 12, 8)
        c_lay.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setPixmap(create_app_icon_pixmap(74))
        c_lay.addWidget(icon_lbl)

        h1 = QLabel("Separate color and B&W\npages for printing")
        h1.setProperty("role", "h1")
        h1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h1.setWordWrap(True)
        h1.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        h1.setMinimumHeight(76)
        c_lay.addWidget(h1)

        sub = QLabel("Drop a PDF anywhere in this window.")
        sub.setProperty("role", "note")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        c_lay.addWidget(sub)

        c_lay.addSpacing(4)

        self._btn_choose = QPushButton("Choose PDF…")
        self._btn_choose.setProperty("variant", "heroPrimary")
        self._btn_choose.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_choose.clicked.connect(self.browse_pdf)
        c_lay.addWidget(self._btn_choose, 0, Qt.AlignmentFlag.AlignHCenter)

        self._btn_sample = QPushButton("Try a sample PDF")
        self._btn_sample.setProperty("variant", "link")
        self._btn_sample.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_sample.setVisible(_find_sample_pdf() is not None)
        self._btn_sample.clicked.connect(self.open_sample_pdf)
        c_lay.addWidget(self._btn_sample, 0, Qt.AlignmentFlag.AlignHCenter)

        # Full-width Recent File row (middle-truncated filename + crisp Resume action, ZERO clipping!)
        self._recent_box = QWidget()
        r_lay = QVBoxLayout(self._recent_box)
        r_lay.setContentsMargins(0, 22, 0, 0)
        r_lay.setSpacing(6)

        lbl_rec = QLabel("Recent")
        lbl_rec.setProperty("role", "h3")
        lbl_rec.setContentsMargins(4, 0, 0, 0)
        r_lay.addWidget(lbl_rec)

        self._btn_recent = QPushButton()
        self._btn_recent.setProperty("variant", "recent")
        self._btn_recent.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_recent.clicked.connect(self.return_to_workbench)
        rb_lay = QHBoxLayout(self._btn_recent)
        rb_lay.setContentsMargins(12, 8, 14, 8)
        rb_lay.setSpacing(10)

        self._lbl_recent_ico = QLabel()
        self._lbl_recent_ico.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._lbl_recent_name = QLabel("")
        self._lbl_recent_name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._lbl_recent_resume = QLabel("Resume")
        self._lbl_recent_resume.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        rb_lay.addWidget(self._lbl_recent_ico)
        rb_lay.addWidget(self._lbl_recent_name, 1)
        rb_lay.addWidget(self._lbl_recent_resume)
        r_lay.addWidget(self._btn_recent)

        self._recent_box.setVisible(False)
        c_lay.addWidget(self._recent_box)

        mid_row = QHBoxLayout()
        mid_row.addStretch(1)
        mid_row.addWidget(center_box, 1)
        mid_row.addStretch(1)
        h_root.addLayout(mid_row)
        h_root.addStretch(1)

        self._stack.addWidget(self._home_page)

    def _build_work_view(self) -> None:
        """Workspace: non-glass grid scrolling under floating Liquid Glass toolbar, summary & inspector."""
        self._work_page = QWidget()
        self._work_page.setObjectName("workPage")
        self._work_page.installEventFilter(self)

        # 1. Back layer: Full-width non-glass virtualized page grid
        self._grid = PageGridArea(self._tokens, self._work_page)
        self._grid.pageSelected.connect(self._on_page_selected)
        self._grid.pageEnlargeRequested.connect(self.open_large_preview)
        self._grid.pageOverrideRequested.connect(self.set_page_override)
        self._grid.resetAllOverridesRequested.connect(self.reset_all_overrides)
        self._grid.scrolled.connect(self._on_grid_scrolled)

        # 2. Top scroll-edge fade (softens pages passing under the floating toolbar)
        self._top_fade = TopScrollFade(self._tokens, self._work_page)

        # 3. Floating Top Capsule Toolbar (live-blurs scrolling pages beneath it!)
        self._toolbar = FloatingGlass(self._tokens, role="bar", pill=True, parent=self._work_page)
        self._toolbar.set_backdrop_source(self._grid)
        tb_lay = QHBoxLayout(self._toolbar)
        tb_lay.setContentsMargins(10, 8, 10, 8)
        tb_lay.setSpacing(6)

        self._btn_home = QPushButton()
        self._btn_home.setProperty("variant", "icon")
        self._btn_home.setToolTip("Home")
        self._btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_home.clicked.connect(self.go_home)
        tb_lay.addWidget(self._btn_home)

        doc_col = QVBoxLayout()
        doc_col.setContentsMargins(2, 0, 4, 0)
        doc_col.setSpacing(0)
        self._lbl_doc_name = QLabel("")
        self._lbl_doc_name.setProperty("role", "docTitle")
        self._lbl_doc_pages = QLabel("")
        self._lbl_doc_pages.setProperty("role", "docMeta")
        doc_col.addWidget(self._lbl_doc_name)
        doc_col.addWidget(self._lbl_doc_pages)
        tb_lay.addLayout(doc_col, 1)

        # Primary Filter Segmented Control (All | Color | B&W)
        self._seg_filters = SegmentedControl(
            self._tokens,
            [("all", "All"), ("color", "Color"), ("bw", "B&&W")],
        )
        self._seg_filters.changed.connect(self.set_filter_mode)
        tb_lay.addWidget(self._seg_filters)

        # Contextual Review pill (shown ONLY when near-threshold pages exist!)
        self._btn_review = QPushButton("Review 0")
        self._btn_review.setProperty("variant", "review")
        self._btn_review.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_review.setVisible(False)
        self._btn_review.clicked.connect(self._toggle_review_filter)
        tb_lay.addWidget(self._btn_review)

        # Secondary utility icons grouped by function
        self._btn_more_filters = QPushButton()
        self._btn_more_filters.setProperty("variant", "icon")
        self._btn_more_filters.setToolTip("More filters (Paired, Edited)")
        self._btn_more_filters.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_more_filters.clicked.connect(self._open_filter_popover)
        tb_lay.addWidget(self._btn_more_filters)

        self._btn_copy_menu = QPushButton()
        self._btn_copy_menu.setProperty("variant", "icon")
        self._btn_copy_menu.setToolTip("Copy page ranges")
        self._btn_copy_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_copy_menu.clicked.connect(self._open_copy_popover)
        tb_lay.addWidget(self._btn_copy_menu)

        self._btn_insp_toggle = QPushButton()
        self._btn_insp_toggle.setProperty("variant", "icon")
        self._btn_insp_toggle.setToolTip("Show or hide inspector")
        self._btn_insp_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_insp_toggle.clicked.connect(self.toggle_inspector)
        tb_lay.addWidget(self._btn_insp_toggle)

        self._btn_work_more = QPushButton()
        self._btn_work_more.setProperty("variant", "icon")
        self._btn_work_more.setToolTip("More options")
        self._btn_work_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_work_more.clicked.connect(lambda: self._open_more_popover(self._btn_work_more))
        tb_lay.addWidget(self._btn_work_more)

        # Single prominent workspace CTA: Export…
        self._btn_export = QPushButton("Export…")
        self._btn_export.setProperty("variant", "primary")
        self._btn_export.setToolTip("Export split PDFs (Ctrl+E)")
        self._btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_export.clicked.connect(self.open_export_dialog)
        tb_lay.addWidget(self._btn_export)

        # 4. Floating Bottom Capsules: Summary (click for ranges popover) + Thumbnail Size Zoom
        self._summary_capsule = FloatingGlass(self._tokens, role="bar", pill=True, parent=self._work_page)
        self._summary_capsule.set_backdrop_source(self._grid)
        sc_lay = QHBoxLayout(self._summary_capsule)
        sc_lay.setContentsMargins(6, 2, 6, 2)
        self._btn_summary = QPushButton("0 color · 0 B&&W · 0 sheets")
        self._btn_summary.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_summary.setToolTip("Click to view and copy page ranges")
        self._btn_summary.clicked.connect(self._open_ranges_popover)
        sc_lay.addWidget(self._btn_summary)

        self._zoom_capsule = FloatingGlass(self._tokens, role="bar", pill=True, parent=self._work_page)
        self._zoom_capsule.set_backdrop_source(self._grid)
        zc_lay = QHBoxLayout(self._zoom_capsule)
        zc_lay.setContentsMargins(12, 4, 14, 4)
        zc_lay.setSpacing(8)
        self._lbl_zoom_ico = QLabel()
        self._sl_zoom = LiquidGlassSlider(
            self._tokens,
            minimum=110,
            maximum=260,
            value=160,
            compact=True,
        )
        self._sl_zoom.setFixedWidth(104)
        self._sl_zoom.setToolTip("Thumbnail size")
        self._sl_zoom.valueChanged.connect(self._on_zoom_changed)
        zc_lay.addWidget(self._lbl_zoom_ico)
        zc_lay.addWidget(self._sl_zoom)

        # 5. Floating Right-Hand Resizable Inspector (Page | Document tabs)
        self._inspector = InspectorPanel(self._tokens, self._work_page)
        self._inspector.settingsChanged.connect(self._on_settings_changed)
        self._inspector.doubleSidedChanged.connect(self._on_duplex_changed)
        self._inspector.highlightPixelsToggled.connect(self._on_highlight_toggled)
        self._inspector.overrideRequested.connect(self.set_page_override)
        self._inspector.stepPageRequested.connect(self.step_page)
        self._inspector.enlargeRequested.connect(self._enlarge_selected_page)
        self._inspector.widthResizeRequested.connect(self._set_inspector_width)

        self._stack.addWidget(self._work_page)

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.browse_pdf)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self._shortcut_export)

    def _shortcut_export(self) -> None:
        if self._stack.currentIndex() == 1 and self._summary is not None:
            self.open_export_dialog()

    # ── Overlay Geometry Management ─────────────────────────────────────────
    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Resize:
            if watched is self._work_page:
                self._layout_workspace()
            elif watched is self._stage:
                self._layout_stage_overlays()
        return super().eventFilter(watched, event)

    def _layout_workspace(self) -> None:
        w = self._work_page.width()
        h = self._work_page.height()
        if w <= 0 or h <= 0:
            return

        insp_w = self._inspector_width if self._inspector_open else 0
        right_edge = w - (insp_w + 24) if self._inspector_open else w

        # Grid fills entire left region behind floating toolbar & bottom capsules
        self._grid.setGeometry(0, 0, max(200, right_edge), h)
        self._top_fade.setGeometry(0, 0, max(200, right_edge), 70)

        # Floating top capsule toolbar
        tb_w = max(280, right_edge - 24)
        self._toolbar.setGeometry(12, 8, tb_w, 52)
        self._update_elided_doc_title()

        # Floating bottom capsules centered inside grid region
        self._summary_capsule.adjustSize()
        sw = max(210, self._summary_capsule.sizeHint().width())
        zw = 140
        show_zoom = right_edge >= 480
        self._zoom_capsule.setVisible(show_zoom)
        total_w = sw + (8 + zw if show_zoom else 0)
        bx = max(12, (right_edge - total_w) // 2)
        by = h - 54
        self._summary_capsule.setGeometry(bx, by, sw, 42)
        if show_zoom:
            self._zoom_capsule.setGeometry(bx + sw + 8, by, zw, 42)

        # Floating right-hand inspector
        self._inspector.setVisible(self._inspector_open)
        if self._inspector_open:
            self._inspector.setGeometry(w - insp_w - 12, 8, insp_w, max(200, h - 20))

        self._top_fade.raise_()
        self._toolbar.raise_()
        self._summary_capsule.raise_()
        self._zoom_capsule.raise_()
        self._inspector.raise_()

    def _layout_stage_overlays(self) -> None:
        w = self._stage.width()
        h = self._stage.height()
        self._drop_overlay.setGeometry(10, 10, max(100, w - 20), max(100, h - 20))
        if self._prog_capsule.isVisible():
            self._prog_capsule.adjustSize()
            pw = self._prog_capsule.sizeHint().width()
            self._prog_capsule.setGeometry((w - pw) // 2, h - 108, pw, 44)
            self._prog_capsule.raise_()
        if self._toast_box.isVisible():
            self._toast_box.adjustSize()
            tw = min(w - 32, self._toast_box.sizeHint().width())
            self._toast_box.setGeometry((w - tw) // 2, h - 106, tw, 38)
            self._toast_box.raise_()
        self._update_elided_recent_name()

    def _on_grid_scrolled(self) -> None:
        self._toolbar.update()
        self._summary_capsule.update()
        self._zoom_capsule.update()

    def _on_zoom_changed(self, value: int) -> None:
        self._grid.set_thumbnail_size(value)
        self._on_grid_scrolled()

    def _set_inspector_width(self, new_w: int) -> None:
        self._inspector_width = max(300, min(480, new_w))
        self._layout_workspace()

    def toggle_inspector(self) -> None:
        self._inspector_open = not self._inspector_open
        self._sync_inspector_toggle_btn()
        self._layout_workspace()

    def _sync_inspector_toggle_btn(self) -> None:
        self._btn_insp_toggle.setProperty("active", "true" if self._inspector_open else "false")
        self._btn_insp_toggle.style().unpolish(self._btn_insp_toggle)
        self._btn_insp_toggle.style().polish(self._btn_insp_toggle)

    # ── Theme & Glass Appearance (macOS 27 Slider + Windows 11 Live Acrylic) ─
    def _sync_native_acrylic(self) -> None:
        want = self._native_acrylic_supported and not self._solid_panels
        self._acrylic_active = apply_native_acrylic_backdrop(
            int(self.winId()),
            enabled=want,
            dark=(self._tokens.mode == "dark"),
        )
        t = self._tokens
        self.setStyleSheet(build_stylesheet(t, transparent_window=self._acrylic_active))
        if self._acrylic_active:
            self._home_page.setStyleSheet("QWidget#homePage { background: transparent; }")
            self._work_page.setStyleSheet("QWidget#workPage { background: transparent; }")
            self._stage.setStyleSheet("QWidget#stage { background: transparent; }")
            self._stack.setStyleSheet("QStackedWidget#mainStack { background: transparent; }")
            self._grid.set_transparent_canvas(True)
            self._top_fade.set_fade_enabled(False)
        else:
            self._home_page.setStyleSheet(f"QWidget#homePage {{ background-color: {t.canvas}; }}")
            self._work_page.setStyleSheet(f"QWidget#workPage {{ background-color: {t.canvas}; }}")
            self._stage.setStyleSheet(f"QWidget#stage {{ background-color: {t.canvas}; }}")
            self._stack.setStyleSheet(f"QStackedWidget#mainStack {{ background-color: {t.canvas}; }}")
            self._grid.set_transparent_canvas(False)
            self._top_fade.set_fade_enabled(True)
        self.update()

    def _apply_tokens(self) -> None:
        self._tokens = self._resolve_tokens()
        t = self._tokens

        self._grid.set_tokens(t)
        self._top_fade.set_tokens(t)
        self._toolbar.set_tokens(t)
        self._summary_capsule.set_tokens(t)
        self._zoom_capsule.set_tokens(t)
        self._prog_capsule.set_tokens(t)
        self._inspector.set_tokens(t)
        self._seg_filters.set_tokens(t)
        self._sl_zoom.set_tokens(t)

        # Icons
        self._btn_home.setIcon(make_glyph_icon("home", t.text, 17))
        self._btn_more_filters.setIcon(make_glyph_icon("filter", t.text, 17))
        self._btn_copy_menu.setIcon(make_glyph_icon("copy", t.text, 17))
        self._btn_insp_toggle.setIcon(make_glyph_icon("side", t.text, 17))
        self._btn_work_more.setIcon(make_glyph_icon("more", t.text, 17))
        self._btn_home_more.setIcon(make_glyph_icon("more", t.text, 17))
        self._lbl_zoom_ico.setPixmap(make_glyph_icon("grid", t.text2, 16).pixmap(16, 16))
        self._lbl_recent_ico.setPixmap(make_glyph_icon("doc", t.text2, 18).pixmap(18, 18))
        self._lbl_recent_resume.setStyleSheet(f"color: {t.accent}; font-weight: 600; background: transparent;")

        veil_bg = "rgba(18, 21, 26, 0.42)" if t.mode == "dark" else "rgba(240, 244, 249, 0.56)"
        card_bg = "rgba(28, 31, 37, 0.90)" if t.mode == "dark" else "rgba(255, 255, 255, 0.92)"
        card_rim = "rgba(255, 255, 255, 0.22)" if t.mode == "dark" else "rgba(255, 255, 255, 0.95)"
        self._drop_overlay.setStyleSheet(
            f"QFrame#dropOverlay {{ background-color: {veil_bg}; border: 2px dashed {t.accent};"
            f" border-radius: 18px; }}"
        )
        self._drop_card.setStyleSheet(
            f"QFrame#dropCard {{ background-color: {card_bg}; border: 1px solid {card_rim};"
            f" border-radius: 22px; }}"
        )
        self._drop_title.setStyleSheet(
            f"color: {t.text}; font-size: 19px; font-weight: 600; background: transparent;"
        )
        self._drop_sub.setStyleSheet(
            f"color: {t.text2}; font-size: 13px; background: transparent;"
        )

        self._sync_inspector_toggle_btn()
        self._sync_native_acrylic()

        if self._settings_dlg is not None and self._settings_dlg.isVisible():
            self._settings_dlg.refresh_tokens(t)

    def paintEvent(self, event) -> None:  # noqa: N802
        if self._acrylic_active:
            # Clear client surface to alpha=1 (0.4% opacity): visually 100% see-through Windows 11
            # DWM Acrylic blur while keeping mouse clicks, scroll wheel & drag-drop solid!
            p = QPainter(self)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            veil = QColor(26, 28, 31, 1) if self._tokens.mode == "dark" else QColor(233, 235, 238, 1)
            p.fillRect(self.rect(), veil)
            p.end()
            return
        super().paintEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_native_acrylic()
        self._layout_workspace()
        self._layout_stage_overlays()

    def set_theme_preference(self, pref: str) -> None:
        if pref in ("system", "light", "dark"):
            self._theme_pref = pref
            self._apply_tokens()

    def set_glass_tint(self, tint: float) -> None:
        self._glass_tint = max(0.20, min(0.92, float(tint)))
        self._apply_tokens()

    def set_reduce_transparency(self, solid: bool) -> None:
        self._solid_panels = bool(solid)
        self._apply_tokens()

    # ── Navigation (Clean Home vs. Workspace) ───────────────────────────────
    def go_home(self) -> None:
        self._stack.setCurrentIndex(0)
        if self._analysis is not None:
            self._recent_box.setVisible(True)
            self._update_elided_recent_name()
        else:
            self._recent_box.setVisible(False)

    def return_to_workbench(self) -> None:
        if self._analysis is not None:
            self._stack.setCurrentIndex(1)
            self._layout_workspace()

    def _update_elided_doc_title(self) -> None:
        if self._analysis is None:
            return
        full = self._analysis.pdf_path.name
        avail = max(110, min(280, self._toolbar.width() - 560))
        fm = QFontMetrics(self._lbl_doc_name.font())
        self._lbl_doc_name.setText(fm.elidedText(full, Qt.TextElideMode.ElideMiddle, avail))
        self._lbl_doc_name.setToolTip(full)

    def _update_elided_recent_name(self) -> None:
        if self._analysis is None:
            return
        full = self._analysis.pdf_path.name
        avail = max(180, self._btn_recent.width() - 120)
        fm = QFontMetrics(self._lbl_recent_name.font())
        self._lbl_recent_name.setText(fm.elidedText(full, Qt.TextElideMode.ElideMiddle, avail))
        self._btn_recent.setToolTip(f"Resume {full}")

    # ── Native Drag & Drop ──────────────────────────────────────────────────
    def _set_drop_active(self, active: bool) -> None:
        self._drop_overlay.setVisible(active)
        if active:
            self._drop_overlay.raise_()
        # Hide Home hero while dragging so centered drop card never collides with Home heading
        self._home_center.setVisible(not active)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf"):
                    self._set_drop_active(True)
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:  # noqa: N802
        self._set_drop_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self._set_drop_active(False)
        for url in event.mimeData().urls():
            if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf"):
                self.open_pdf(Path(url.toLocalFile()))
                event.acceptProposedAction()
                return
        event.ignore()

    # ── Document Loading & Multi-Core Scan ──────────────────────────────────
    def browse_pdf(self) -> None:
        start_dir = str(self._analysis.pdf_path.parent) if self._analysis else str(Path.home())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose PDF Document",
            start_dir,
            "PDF Documents (*.pdf);;All Files (*.*)",
        )
        if file_path:
            self.open_pdf(Path(file_path))

    def open_sample_pdf(self) -> None:
        sample = _find_sample_pdf()
        if sample is not None:
            self.open_pdf(sample)

    def open_pdf(self, pdf_path: Path, password: str | None = None) -> None:
        if self._scan_runner is not None and self._scan_runner.is_running:
            return
        if not pdf_path.exists():
            QMessageBox.warning(self, "File Not Found", f"Could not locate:\n{pdf_path}")
            return

        self._prog_bar.setRange(0, 100)
        self._prog_bar.setValue(0)
        self._lbl_prog.setText(f"Scanning {pdf_path.name}…")
        self._prog_capsule.setVisible(True)
        self._layout_stage_overlays()

        runner = AnalyzeRunner(pdf_path, password=password, parent=self)
        runner.progress.connect(self._on_scan_progress)
        runner.finished.connect(self._on_scan_finished)
        runner.passwordRequired.connect(self._on_password_required)
        runner.cancelled.connect(self._on_scan_cancelled)
        runner.failed.connect(self._on_scan_failed)
        runner.done.connect(lambda r=runner: self._clear_scan_runner(r))
        self._scan_runner = runner
        runner.start()

    def _clear_scan_runner(self, runner: AnalyzeRunner) -> None:
        if self._scan_runner is runner:
            self._scan_runner = None
        runner.deleteLater()

    def _on_scan_progress(self, current: int, total: int) -> None:
        self._prog_bar.setValue(int((current / max(total, 1)) * 100))
        self._lbl_prog.setText(f"Scanning page {current} of {total}…")

    def _on_password_required(self, pdf_path_str: str) -> None:
        self._prog_capsule.setVisible(False)
        pwd, ok = QInputDialog.getText(
            self,
            "Password-Protected PDF",
            f"Enter password to unlock '{Path(pdf_path_str).name}':",
            QLineEdit.EchoMode.Password,
        )
        if ok and pwd:
            self.open_pdf(Path(pdf_path_str), password=pwd)

    def _on_scan_cancelled(self) -> None:
        self._prog_capsule.setVisible(False)
        self.show_toast("Scan cancelled.")

    def _on_scan_failed(self, err_msg: str) -> None:
        self._prog_capsule.setVisible(False)
        QMessageBox.critical(self, "PDF Analysis Error", f"Could not analyze PDF:\n{err_msg}")

    def _on_scan_finished(self, result: AnalysisResult) -> None:
        self._prog_capsule.setVisible(False)
        self._analysis = result
        self._overrides.clear()
        self._selected_page_index = 0 if result.total_pages > 0 else None

        self._lbl_doc_pages.setText(f"{result.total_pages} pages")
        self._stack.setCurrentIndex(1)
        self._layout_workspace()
        self._update_elided_doc_title()
        self._reclassify(reset_model=True)

        if result.total_pages > 0:
            self._select_page(0)

    # ── Instant (<2ms) Re-Classification, Filtering & Selection ─────────────
    def _reclassify(self, *, reset_model: bool = False) -> None:
        if self._analysis is None:
            return
        summary = classify_pages(
            self._analysis.pages,
            self._inspector.current_settings,
            is_double_sided=self._inspector.is_double_sided,
            overrides=self._overrides,
        )
        self._summary = summary

        if reset_model:
            self._grid.set_document(self._analysis.pages, summary)
        else:
            self._grid.update_summary(summary)

        # Update primary filter counts (All | Color | B&W)
        self._seg_filters.update_label("all", f"All {summary.total_pages}")
        self._seg_filters.update_label("color", f"Color {len(summary.color_pages)}")
        self._seg_filters.update_label("bw", f"B&&W {len(summary.bw_pages)}")

        # Contextual amber Review pill (shown ONLY when near-threshold pages exist)
        rev_count = len(summary.review_pages)
        self._btn_review.setText(f"Review {rev_count}")
        self._btn_review.setVisible(rev_count > 0 or self._grid.filter_mode == "review")

        # Highlight secondary filter icon when paired/edited filter is active
        sec_active = self._grid.filter_mode in ("paired", "edited")
        self._btn_more_filters.setProperty("active", "true" if sec_active else "false")
        self._btn_more_filters.style().unpolish(self._btn_more_filters)
        self._btn_more_filters.style().polish(self._btn_more_filters)

        # Compact floating summary pill
        total_sheets = summary.color_sheets + summary.bw_sheets
        self._btn_summary.setText(
            f"{len(summary.color_pages)} color  ·  {len(summary.bw_pages)} B&&W  ·  {total_sheets} sheets"
        )
        self._layout_workspace()

        self._inspector.update_summary(summary)
        if self._selected_page_index is not None and self._selected_page_index < summary.total_pages:
            self._inspector.set_selected_page(summary.pages[self._selected_page_index])
            self._request_page_preview(self._selected_page_index)

        self._on_grid_scrolled()

    def set_filter_mode(self, mode: str) -> None:
        self._grid.set_filter(mode)
        if mode in ("all", "color", "bw"):
            self._seg_filters.set_active(mode)
        else:
            self._seg_filters.set_active("")
        sec_active = mode in ("paired", "edited")
        self._btn_more_filters.setProperty("active", "true" if sec_active else "false")
        self._btn_more_filters.style().unpolish(self._btn_more_filters)
        self._btn_more_filters.style().polish(self._btn_more_filters)

        vis = self._grid.visible_pages
        if vis and self._selected_page_index not in vis:
            self._select_page(vis[0])
        self._on_grid_scrolled()

    def _toggle_review_filter(self) -> None:
        if self._grid.filter_mode == "review":
            self.set_filter_mode("all")
            return
        self.set_filter_mode("review")
        if self._summary and self._summary.review_pages:
            self._select_page(self._summary.review_pages[0], scroll=True)
            self._inspector.show_tab("page")
            if not self._inspector_open:
                self.toggle_inspector()

    def _select_page(self, page_index: int, *, scroll: bool = False) -> None:
        self._grid.set_selected_page(page_index, scroll_into_view=scroll)
        self._on_page_selected(page_index)

    def _on_page_selected(self, page_index: int) -> None:
        if self._summary is None or page_index < 0 or page_index >= self._summary.total_pages:
            return
        self._selected_page_index = page_index
        self._inspector.set_selected_page(self._summary.pages[page_index])
        self._request_page_preview(page_index)

    def step_page(self, delta: int) -> None:
        vis = self._grid.visible_pages
        if not vis:
            return
        idx = vis.index(self._selected_page_index) if self._selected_page_index in vis else 0
        nxt = max(0, min(len(vis) - 1, idx + delta))
        self._select_page(vis[nxt], scroll=True)

    def _on_settings_changed(self, _settings: DetectionSettings) -> None:
        self._reclassify(reset_model=False)

    def _on_duplex_changed(self, _checked: bool) -> None:
        self._reclassify(reset_model=False)

    def _on_highlight_toggled(self, _checked: bool) -> None:
        if self._selected_page_index is not None:
            self._request_page_preview(self._selected_page_index)

    def set_page_override(self, page_index: int, value: bool | None) -> None:
        if value is None:
            self._overrides.pop(page_index, None)
        else:
            self._overrides[page_index] = bool(value)
        self._reclassify(reset_model=False)

    def reset_all_overrides(self) -> None:
        if not self._overrides:
            return
        self._overrides.clear()
        self._reclassify(reset_model=False)
        self.show_toast("Cleared all page edits.")

    # ── Async High-Res Page Preview & Lightbox ──────────────────────────────
    def _request_page_preview(self, page_index: int) -> None:
        if self._analysis is None:
            return
        self._pending_preview_page = page_index
        self._preview_timer.start(25)

    def _dispatch_preview_runner(self) -> None:
        if self._analysis is None or self._pending_preview_page is None:
            return
        if self._preview_runner is not None and self._preview_runner.is_running:
            return
        page_index = self._pending_preview_page
        self._pending_preview_page = None
        self._preview_req_id += 1
        req_id = self._preview_req_id

        runner = PreviewRunner(
            req_id,
            self._analysis.pdf_path,
            page_index,
            self._inspector.current_settings,
            self._inspector.highlight_enabled,
            password=self._analysis.password,
            parent=self,
        )
        runner.ready.connect(self._on_preview_ready)
        runner.done.connect(lambda r=runner: self._on_preview_runner_done(r))
        self._preview_runner = runner
        runner.start()

    def _on_preview_runner_done(self, runner: PreviewRunner) -> None:
        if self._preview_runner is runner:
            self._preview_runner = None
        runner.deleteLater()
        if self._pending_preview_page is not None:
            self._dispatch_preview_runner()

    def _on_preview_ready(self, req_id: int, page_index: int, png_bytes: bytes, _frac: float) -> None:
        if req_id != self._preview_req_id or page_index != self._selected_page_index:
            return
        self._inspector.set_preview_png(png_bytes)

    def _enlarge_selected_page(self) -> None:
        if self._selected_page_index is not None:
            self.open_large_preview(self._selected_page_index)

    def open_large_preview(self, page_index: int) -> None:
        if self._analysis is None:
            return
        try:
            png, _, _, _ = render_page_preview(
                self._analysis.pdf_path,
                page_index,
                self._inspector.current_settings,
                max_dimension=1360,
                highlight_color_pixels=self._inspector.highlight_enabled,
                password=self._analysis.password,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Preview Error", str(exc))
            return
        dlg = LargePreviewDialog(
            self._tokens,
            page_index + 1,
            png,
            highlight=self._inspector.highlight_enabled,
            parent=self,
        )
        dlg.exec()

    # ── Floating Popovers (Filter, Copy, Ranges, More) ──────────────────────
    def _open_filter_popover(self) -> None:
        if self._summary is None:
            return
        pop = GlassPopover(self._tokens, self)
        pop.add_item(
            "Added for two-sided",
            lambda: self.set_filter_mode("paired"),
            right_text=str(len(self._summary.paired_pages)),
        )
        pop.add_item(
            "Edited by you",
            lambda: self.set_filter_mode("edited"),
            right_text=str(len(self._summary.manual_pages)),
        )
        pop.add_separator()
        pop.add_item("Show all pages", lambda: self.set_filter_mode("all"))
        pop.show_anchored(self._btn_more_filters)

    def _open_copy_popover(self) -> None:
        if self._summary is None:
            return
        pop = GlassPopover(self._tokens, self)
        pop.add_item(
            "Copy color page ranges",
            lambda: self.copy_ranges("color"),
            enabled=bool(self._summary.color_pages),
        )
        pop.add_item(
            "Copy B&W page ranges",
            lambda: self.copy_ranges("bw"),
            enabled=bool(self._summary.bw_pages),
        )
        pop.show_anchored(self._btn_copy_menu)

    def _open_ranges_popover(self) -> None:
        if self._summary is None:
            return
        s = self._summary
        pop = GlassPopover(self._tokens, self)
        paired_note = (
            f"\n{len(s.color_pages) - len(s.paired_pages)} detected + {len(s.paired_pages)} added for two-sided"
            if s.is_double_sided and s.paired_pages
            else ""
        )
        pop.add_info_block(
            f"Color: {len(s.color_pages)} pages, {s.color_sheets} sheets",
            s.color_ranges_text + paired_note,
        )
        pop.add_info_block(
            f"B&W: {len(s.bw_pages)} pages, {s.bw_sheets} sheets",
            s.bw_ranges_text,
        )
        pop.add_separator()
        pop.add_item(
            "Copy color page ranges",
            lambda: self.copy_ranges("color"),
            enabled=bool(s.color_pages),
        )
        pop.add_item(
            "Copy B&W page ranges",
            lambda: self.copy_ranges("bw"),
            enabled=bool(s.bw_pages),
        )
        pop.show_anchored(self._summary_capsule, center=True)

    def _open_more_popover(self, anchor: QWidget) -> None:
        pop = GlassPopover(self._tokens, self)
        pop.add_item("Open PDF…", self.browse_pdf, right_text="Ctrl+O")
        if self._stack.currentIndex() == 1 and self._summary is not None:
            pop.add_item(
                "Copy color page ranges",
                lambda: self.copy_ranges("color"),
                enabled=bool(self._summary.color_pages),
            )
            pop.add_item(
                "Copy B&W page ranges",
                lambda: self.copy_ranges("bw"),
                enabled=bool(self._summary.bw_pages),
            )
        pop.add_separator()
        pop.add_item("Settings…", self.open_settings_dialog)
        pop.add_item("About", self.open_about_dialog)
        pop.show_anchored(anchor)

    def copy_ranges(self, bucket: str) -> None:
        if self._summary is None:
            return
        text = self._summary.color_ranges_text if bucket == "color" else self._summary.bw_ranges_text
        if text == "None":
            self.show_toast(f"No {'color' if bucket == 'color' else 'B&W'} pages to copy.")
            return
        QApplication.clipboard().setText(text)
        self.show_toast(f"Copied: {text}")

    # ── Settings, About & Unified Export Dialog ─────────────────────────────
    def open_settings_dialog(self) -> None:
        dlg = SettingsDialog(
            self._tokens,
            theme_pref=self._theme_pref,
            tint=self._glass_tint,
            solid=self._solid_panels,
            parent=self,
        )
        dlg.themePrefChanged.connect(self.set_theme_preference)
        dlg.glassTintChanged.connect(self.set_glass_tint)
        dlg.reduceTransparencyChanged.connect(self.set_reduce_transparency)
        self._settings_dlg = dlg
        dlg.exec()
        self._settings_dlg = None

    def open_about_dialog(self) -> None:
        AboutDialog(self._tokens, self).exec()

    def open_export_dialog(self) -> None:
        if self._analysis is None or self._summary is None:
            return
        if self._export_runner is not None and self._export_runner.is_running:
            return

        dlg = ExportDialog(
            self._tokens,
            self._summary,
            grayscale_default=self._grayscale_default,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        mode = dlg.selected_mode
        convert_gray = dlg.convert_grayscale
        self._grayscale_default = convert_gray

        src_dir = str(self._analysis.pdf_path.parent)
        stem = self._analysis.pdf_path.stem
        color_out: Path | None = None
        bw_out: Path | None = None

        if mode == "both":
            folder = QFileDialog.getExistingDirectory(self, "Choose Output Folder", src_dir)
            if not folder:
                return
            out_dir = Path(folder)
            if self._summary.color_pages:
                color_out = out_dir / f"{stem}_color.pdf"
            if self._summary.bw_pages:
                bw_out = out_dir / f"{stem}_bw.pdf"
            existing = [p.name for p in (color_out, bw_out) if p is not None and p.exists()]
            if existing:
                ans = QMessageBox.question(
                    self,
                    "Overwrite Existing Files?",
                    "The following files already exist:\n\n"
                    + "\n".join(f"• {name}" for name in existing)
                    + "\n\nOverwrite them?",
                )
                if ans != QMessageBox.StandardButton.Yes:
                    return
        elif mode == "color":
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                "Save Color Pages PDF",
                str(Path(src_dir) / f"{stem}_color.pdf"),
                "PDF Documents (*.pdf)",
            )
            if not chosen:
                return
            color_out = Path(chosen)
        else:
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                "Save B&W Pages PDF",
                str(Path(src_dir) / f"{stem}_bw.pdf"),
                "PDF Documents (*.pdf)",
            )
            if not chosen:
                return
            bw_out = Path(chosen)

        self.start_export(color_out=color_out, bw_out=bw_out, convert_grayscale=convert_gray)

    def start_export(
        self,
        *,
        color_out: Path | None,
        bw_out: Path | None,
        convert_grayscale: bool = False,
    ) -> None:
        if self._analysis is None or self._summary is None:
            return
        self._prog_bar.setRange(0, 100)
        self._prog_bar.setValue(0)
        self._lbl_prog.setText("Exporting PDF files…")
        self._prog_capsule.setVisible(True)
        self._layout_stage_overlays()

        runner = ExportRunner(
            self._analysis.pdf_path,
            self._summary,
            color_output_path=color_out,
            bw_output_path=bw_out,
            convert_bw_to_grayscale=convert_grayscale,
            page_telemetries=self._analysis.pages,
            password=self._analysis.password,
            parent=self,
        )
        runner.progress.connect(self._on_export_progress)
        runner.finished.connect(self._on_export_finished)
        runner.cancelled.connect(self._on_export_cancelled)
        runner.failed.connect(self._on_export_failed)
        runner.done.connect(lambda r=runner: self._clear_export_runner(r))
        self._export_runner = runner
        runner.start()

    def _clear_export_runner(self, runner: ExportRunner) -> None:
        if self._export_runner is runner:
            self._export_runner = None
        runner.deleteLater()

    def _on_export_progress(self, current: int, total: int, message: str) -> None:
        self._prog_bar.setValue(int((current / max(total, 1)) * 100))
        self._lbl_prog.setText(f"{message} ({current}/{total})")

    def _on_export_finished(self, result: ExportResult) -> None:
        self._prog_capsule.setVisible(False)
        written: list[str] = []
        target_dir: Path | None = None
        if result.color_path is not None:
            written.append(f"Color ({result.color_page_count}p)")
            target_dir = result.color_path.parent
        if result.bw_path is not None:
            written.append(f"B&W ({result.bw_page_count}p)")
            target_dir = result.bw_path.parent
        if target_dir is not None:
            self._last_export_dir = target_dir
        msg = "Exported " + " & ".join(written) if written else "No files were created."
        self.show_toast(msg, show_folder=(target_dir is not None), duration_ms=5500)

    def _on_export_cancelled(self) -> None:
        self._prog_capsule.setVisible(False)
        self.show_toast("Export cancelled.")

    def _on_export_failed(self, err_msg: str) -> None:
        self._prog_capsule.setVisible(False)
        QMessageBox.critical(self, "Export Error", f"Failed to save PDF:\n{err_msg}")

    def _cancel_active_task(self) -> None:
        if self._scan_runner is not None:
            self._scan_runner.cancel()
        if self._export_runner is not None:
            self._export_runner.cancel()

    def _open_last_export_folder(self) -> None:
        if self._last_export_dir is not None and self._last_export_dir.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._last_export_dir)))

    def show_toast(self, message: str, *, show_folder: bool = False, duration_ms: int = 3400) -> None:
        self._lbl_toast.setText(message)
        self._btn_toast_folder.setVisible(show_folder)
        self._toast_box.setVisible(True)
        self._layout_stage_overlays()
        self._toast_timer.start(duration_ms)

    def _hide_toast(self) -> None:
        self._toast_box.setVisible(False)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._preview_timer.stop()
        self._cancel_active_task()
        for runner in (self._scan_runner, self._export_runner, self._preview_runner):
            if runner is not None:
                runner.wait(2.0)
        super().closeEvent(event)


def run_app(argv: list[str] | None = None) -> int:
    """Launch the redesigned PySide6 Desktop Liquid Glass application."""
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(create_app_icon())

    win = PDFSeparatorWindow(initial_theme="system")
    win.show()

    args = argv if argv is not None else sys.argv[1:]
    for arg in args:
        if not arg.startswith("-") and arg.lower().endswith(".pdf"):
            candidate = Path(arg)
            if candidate.exists():
                QTimer.singleShot(50, lambda p=candidate: win.open_pdf(p))
                break

    return app.exec()
