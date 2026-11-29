"""Main Desktop Liquid Glass Workbench window for PDF Color & B&W Separator."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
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
)
from pdf_separator.gui.controls import GlassCheckBox
from pdf_separator.gui.glass import AuroraCanvas, GlassPanel, ScrollEdgeFade
from pdf_separator.gui.icons import create_app_icon, create_app_icon_pixmap, make_glyph_icon
from pdf_separator.gui.inspector import InspectorPanel
from pdf_separator.gui.page_grid import PageGridModel, PageGridView
from pdf_separator.gui.theme import build_stylesheet, get_palette
from pdf_separator.gui.win_backdrop import (
    apply_native_acrylic_backdrop,
    is_win11_acrylic_supported,
)
from pdf_separator.gui.workers import AnalyzeRunner, ExportRunner, PreviewRunner
from pdf_separator.presets import DetectionSettings


def _find_sample_pdf() -> Path | None:
    """Locate bundled example.pdf from source checkout or PyInstaller bundle."""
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


class AboutGlassDialog(QDialog):
    """Frosted Liquid Glass About dialog with attribution and keyboard shortcuts."""

    def __init__(
        self,
        theme_mode: str,
        parent: QWidget | None = None,
        *,
        solid: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {__app_name__}")
        self.setFixedSize(470, 390)
        palette = get_palette(theme_mode, solid=solid)
        self._theme_mode = theme_mode
        self._solid = solid
        self._use_acrylic = is_win11_acrylic_supported() and not solid
        if self._use_acrylic:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self._canvas = AuroraCanvas(palette, native_acrylic=self._use_acrylic)
        root.addWidget(self._canvas)

        c_lay = QVBoxLayout(self._canvas)
        c_lay.setContentsMargins(16, 16, 16, 16)

        panel = GlassPanel(palette, role="panel", radius=8)
        c_lay.addWidget(panel)

        p_lay = QVBoxLayout(panel)
        p_lay.setContentsMargins(20, 18, 20, 18)
        p_lay.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(create_app_icon_pixmap(48))
        hdr.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t1 = QLabel(__app_name__)
        t1.setProperty("role", "title")
        t2 = QLabel(f"Version {__version__}  •  Desktop Liquid Glass Edition")
        t2.setProperty("role", "secondary")
        title_col.addWidget(t1)
        title_col.addWidget(t2)
        hdr.addLayout(title_col, 1)
        p_lay.addLayout(hdr)

        body = QLabel(
            "Developed by Benny Pepper.\n\n"
            "Inspects every PDF page across CPU cores, caches exact chroma/saturation "
            "telemetry for instant (<5ms) threshold tuning, highlights exact color pixels, "
            "supports per-page overrides, duplex sheet pairing, and true grayscale B&W export.\n\n"
            "Keyboard Shortcuts:\n"
            "  • Space / Double-Click: Toggle selected page between Color and B&W\n"
            "  • Right-Click: Force Color, Force B&W, or Reset Overrides\n"
            "  • Drag & Drop: Drop any PDF anywhere on the window\n\n"
            "Inspired by RicePasteM/Color-BW-Separator-for-PDF (MIT License)."
        )
        body.setWordWrap(True)
        body.setProperty("role", "secondary")
        p_lay.addWidget(body, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_ok = QPushButton("Close")
        btn_ok.setProperty("variant", "primary")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.clicked.connect(self.accept)
        btn_row.addWidget(btn_ok)
        p_lay.addLayout(btn_row)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        active = apply_native_acrylic_backdrop(
            int(self.winId()),
            enabled=self._use_acrylic,
            dark=(self._theme_mode == "dark"),
        )
        self._canvas.set_native_acrylic(active)


class PDFSeparatorWindow(QMainWindow):
    """Primary 2-pane Desktop Liquid Glass application window."""

    def __init__(self, initial_theme: str = "light") -> None:
        super().__init__()
        self._theme_mode = initial_theme if initial_theme in ("light", "dark") else "light"
        self._solid_panels = False
        self._native_acrylic = is_win11_acrylic_supported()
        self._palette = get_palette(self._theme_mode, solid=self._solid_panels)

        if self._native_acrylic:
            # Allows Windows 11 DWM Acrylic blur to shine through the client area
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.setWindowTitle(__app_name__)
        self.setWindowIcon(create_app_icon())
        self.resize(1200, 780)
        self.setMinimumSize(940, 620)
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
        self._toast_timer.timeout.connect(self._clear_toast)

        self._build_ui()
        self.apply_theme(self._theme_mode)

    def _build_ui(self) -> None:
        self._canvas = AuroraCanvas(self._palette, native_acrylic=self._native_acrylic)
        self.setCentralWidget(self._canvas)

        root = QVBoxLayout(self._canvas)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # ── 1. TOP FLOATING GLASS CHROME (SINGLE COMPACT ROW) ───────────────
        self._top_bar = GlassPanel(self._palette, role="chrome", radius=8)
        top_lay = QHBoxLayout(self._top_bar)
        top_lay.setContentsMargins(10, 7, 10, 7)
        top_lay.setSpacing(8)

        self._btn_home = QPushButton("Home")
        self._btn_home.setToolTip("Return to Home / Dropzone")
        self._btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_home.setVisible(False)
        self._btn_home.clicked.connect(self.go_home)
        top_lay.addWidget(self._btn_home)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(create_app_icon_pixmap(26))
        top_lay.addWidget(icon_lbl)

        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        self._lbl_app_title = QLabel(__app_name__)
        self._lbl_app_title.setProperty("role", "title")
        self._lbl_doc_meta = QLabel("Drop a PDF anywhere or click Open PDF")
        self._lbl_doc_meta.setProperty("role", "subtle")
        title_box.addWidget(self._lbl_app_title)
        title_box.addWidget(self._lbl_doc_meta)
        top_lay.addLayout(title_box)

        top_lay.addStretch(1)

        self._btn_open = QPushButton("Open PDF")
        self._btn_open.setProperty("variant", "primary")
        self._btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_open.clicked.connect(self.browse_pdf)
        top_lay.addWidget(self._btn_open)

        self._btn_glass_mode = QPushButton("Glass")
        self._btn_glass_mode.setToolTip("Switch between Clear Liquid Glass and Solid Panels (reduced transparency)")
        self._btn_glass_mode.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_glass_mode.clicked.connect(self.toggle_solid_panels)
        top_lay.addWidget(self._btn_glass_mode)

        self._btn_theme = QPushButton("Dark")
        self._btn_theme.setToolTip("Toggle Light / Dark Liquid Glass theme")
        self._btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_theme.clicked.connect(self.toggle_theme)
        top_lay.addWidget(self._btn_theme)

        self._btn_about = QPushButton("About")
        self._btn_about.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_about.clicked.connect(self.show_about_dialog)
        top_lay.addWidget(self._btn_about)

        root.addWidget(self._top_bar)

        # ── 2. MAIN STACK: LANDING DROPZONE vs. ACTIVE 2-PANE WORKBENCH ─────
        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)

        # Page 0: Clean Dropzone Landing State
        landing = QWidget()
        l_lay = QVBoxLayout(landing)
        l_lay.setContentsMargins(0, 0, 0, 0)
        l_lay.addStretch(1)

        self._drop_card = GlassPanel(self._palette, role="panel", radius=8)
        self._drop_card.setFixedWidth(540)
        dc_lay = QVBoxLayout(self._drop_card)
        dc_lay.setContentsMargins(32, 32, 32, 30)
        dc_lay.setSpacing(12)

        hero_icon = QLabel()
        hero_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_icon.setPixmap(create_app_icon_pixmap(64))
        dc_lay.addWidget(hero_icon)

        hero_title = QLabel("Drop a PDF to Separate Color & B&W Pages")
        hero_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_title.setProperty("role", "heroTitle")
        hero_title.setWordWrap(True)
        dc_lay.addWidget(hero_title)

        hero_sub = QLabel(
            "Inspect page thumbnails visually, highlight detected color pixels, "
            "override any page with one click, copy print ranges, or export split PDFs."
        )
        hero_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_sub.setProperty("role", "secondary")
        hero_sub.setWordWrap(True)
        dc_lay.addWidget(hero_sub)

        dc_btns = QHBoxLayout()
        dc_btns.setSpacing(10)
        dc_btns.addStretch(1)

        self._btn_landing_open = QPushButton("Browse PDF File...")
        self._btn_landing_open.setProperty("variant", "primary")
        self._btn_landing_open.setMinimumHeight(38)
        self._btn_landing_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_landing_open.clicked.connect(self.browse_pdf)
        dc_btns.addWidget(self._btn_landing_open)

        self._btn_sample = QPushButton("Try Sample PDF")
        self._btn_sample.setMinimumHeight(36)
        self._btn_sample.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_sample.clicked.connect(self.open_sample_pdf)
        self._btn_sample.setVisible(_find_sample_pdf() is not None)
        dc_btns.addWidget(self._btn_sample)

        self._btn_resume = QPushButton("Return to Document")
        self._btn_resume.setMinimumHeight(36)
        self._btn_resume.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_resume.setVisible(False)
        self._btn_resume.clicked.connect(self.return_to_workbench)
        dc_btns.addWidget(self._btn_resume)

        dc_btns.addStretch(1)
        dc_lay.addSpacing(6)
        dc_lay.addLayout(dc_btns)

        h_center = QHBoxLayout()
        h_center.addStretch(1)
        h_center.addWidget(self._drop_card)
        h_center.addStretch(1)
        l_lay.addLayout(h_center)
        l_lay.addStretch(1)
        self._stack.addWidget(landing)

        # Page 1: Active 2-Pane Workbench
        workbench = QWidget()
        wb_lay = QHBoxLayout(workbench)
        wb_lay.setContentsMargins(0, 0, 0, 0)
        wb_lay.setSpacing(10)

        # Left Pane: Filter Strip + Virtualized Thumbnail Grid + Scroll Edge Fades
        left_col = QVBoxLayout()
        left_col.setSpacing(8)

        # Compact inline filter & copy-ranges strip (single crisp bar)
        self._filter_bar = GlassPanel(self._palette, role="chrome", radius=8)
        fb_lay = QHBoxLayout(self._filter_bar)
        fb_lay.setContentsMargins(10, 6, 10, 6)
        fb_lay.setSpacing(4)

        self._filter_buttons: dict[str, QPushButton] = {}
        for key, label in (
            ("all", "All"),
            ("color", "Color"),
            ("bw", "B&&W"),
            ("paired", "Paired"),
            ("manual", "Manual"),
        ):
            btn = QPushButton(label)
            btn.setProperty("variant", "tab")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self.set_filter_mode(k))
            fb_lay.addWidget(btn)
            self._filter_buttons[key] = btn

        fb_lay.addStretch(1)

        self._btn_copy_color = QPushButton("Copy Color")
        self._btn_copy_color.setProperty("variant", "tab")
        self._btn_copy_color.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_copy_color.setToolTip("Copy compact 1-indexed Color page ranges for Print dialogs")
        self._btn_copy_color.clicked.connect(lambda: self.copy_ranges("color"))
        fb_lay.addWidget(self._btn_copy_color)

        self._btn_copy_bw = QPushButton("Copy B&&W")
        self._btn_copy_bw.setProperty("variant", "tab")
        self._btn_copy_bw.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_copy_bw.setToolTip("Copy compact 1-indexed B&W page ranges for Print dialogs")
        self._btn_copy_bw.clicked.connect(lambda: self.copy_ranges("bw"))
        fb_lay.addWidget(self._btn_copy_bw)

        left_col.addWidget(self._filter_bar)

        # Scrollable Thumbnail Grid wrapped in a relative container with top/bottom ScrollEdgeFade
        self._grid_container = QWidget()
        gc_lay = QVBoxLayout(self._grid_container)
        gc_lay.setContentsMargins(0, 0, 0, 0)
        gc_lay.setSpacing(0)

        self._grid_model = PageGridModel(self)
        self._grid_view = PageGridView(self._palette, self._grid_container)
        self._grid_view.setModel(self._grid_model)
        self._grid_view.pageSelected.connect(self._on_page_selected)
        self._grid_view.pageToggleRequested.connect(self.toggle_page_override)
        self._grid_view.pageOverrideRequested.connect(self.set_page_override)
        self._grid_view.resetAllOverridesRequested.connect(self.reset_all_overrides)
        gc_lay.addWidget(self._grid_view)

        self._top_fade = ScrollEdgeFade(self._palette, edge="top", parent=self._grid_container)
        self._bot_fade = ScrollEdgeFade(self._palette, edge="bottom", parent=self._grid_container)
        self._grid_container.installEventFilter(self)

        left_col.addWidget(self._grid_container, 1)
        wb_lay.addLayout(left_col, 1)

        # Right Pane: Live Page Inspector & Stepped Controls
        self._inspector = InspectorPanel(self._palette)
        self._inspector.settingsChanged.connect(self._on_settings_changed)
        self._inspector.doubleSidedChanged.connect(self._on_duplex_changed)
        self._inspector.highlightPixelsToggled.connect(self._on_highlight_toggled)
        self._inspector.overrideRequested.connect(self.set_page_override)
        wb_lay.addWidget(self._inspector)

        self._stack.addWidget(workbench)

        # ── 3. BOTTOM FLOATING GLASS EXPORT DOCK ────────────────────────────
        self._bottom_dock = GlassPanel(self._palette, role="chrome", radius=8)
        bd_lay = QVBoxLayout(self._bottom_dock)
        bd_lay.setContentsMargins(12, 8, 12, 8)
        bd_lay.setSpacing(6)

        # Progress Strip (shown only during active scan or export)
        self._progress_row = QWidget()
        pr_lay = QHBoxLayout(self._progress_row)
        pr_lay.setContentsMargins(0, 0, 0, 0)
        pr_lay.setSpacing(10)
        self._lbl_progress = QLabel("Scanning PDF...")
        self._lbl_progress.setProperty("role", "secondary")
        self._progress_bar = QProgressBar()
        self._progress_bar.setTextVisible(False)
        self._btn_cancel = QPushButton("Cancel")
        self._btn_cancel.setProperty("variant", "danger")
        self._btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_cancel.clicked.connect(self._cancel_active_task)
        pr_lay.addWidget(self._lbl_progress)
        pr_lay.addWidget(self._progress_bar, 1)
        pr_lay.addWidget(self._btn_cancel)
        self._progress_row.setVisible(False)
        bd_lay.addWidget(self._progress_row)

        # Main Summary + Export Controls Row
        action_row = QHBoxLayout()
        action_row.setSpacing(10)

        summary_col = QVBoxLayout()
        summary_col.setSpacing(1)
        self._lbl_summary = QLabel("Ready: Open or drop a PDF file to begin")
        self._lbl_summary.setStyleSheet("font-weight: 700; font-size: 13px;")
        self._lbl_ranges_hint = QLabel("Double-click any page thumbnail or press Space to toggle Color / B&W.")
        self._lbl_ranges_hint.setProperty("role", "subtle")
        summary_col.addWidget(self._lbl_summary)
        summary_col.addWidget(self._lbl_ranges_hint)
        action_row.addLayout(summary_col, 1)

        self._chk_grayscale_bw = GlassCheckBox("True Grayscale B&W", self._palette)
        self._chk_grayscale_bw.setToolTip(
            "Converts tinted or manually-overridden B&W pages to DeviceGray so print shops never bill them as color"
        )
        action_row.addWidget(self._chk_grayscale_bw)

        self._btn_open_folder = QPushButton("Open Folder")
        self._btn_open_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_open_folder.setVisible(False)
        self._btn_open_folder.clicked.connect(self._open_last_export_folder)
        action_row.addWidget(self._btn_open_folder)

        self._btn_save_color = QPushButton("Save Color")
        self._btn_save_color.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_save_color.setEnabled(False)
        self._btn_save_color.clicked.connect(lambda: self._start_export_dialog(True, False))
        action_row.addWidget(self._btn_save_color)

        self._btn_save_bw = QPushButton("Save B&&W")
        self._btn_save_bw.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_save_bw.setEnabled(False)
        self._btn_save_bw.clicked.connect(lambda: self._start_export_dialog(False, True))
        action_row.addWidget(self._btn_save_bw)

        self._btn_save_both = QPushButton("Export Both PDFs")
        self._btn_save_both.setProperty("variant", "primary")
        self._btn_save_both.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_save_both.setEnabled(False)
        self._btn_save_both.clicked.connect(lambda: self._start_export_dialog(True, True))
        action_row.addWidget(self._btn_save_both)

        bd_lay.addLayout(action_row)
        root.addWidget(self._bottom_dock)

        self.set_filter_mode("all")

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self._grid_container and event.type() == event.Type.Resize:
            w = self._grid_container.width()
            h = self._grid_container.height()
            self._top_fade.setGeometry(0, 0, w, 24)
            self._bot_fade.setGeometry(0, max(0, h - 24), w, 24)
            self._top_fade.raise_()
            self._bot_fade.raise_()
        return super().eventFilter(watched, event)

    # ── Theme Management ────────────────────────────────────────────────────
    def apply_theme(self, mode: str, *, solid: bool | None = None) -> None:
        self._theme_mode = mode if mode in ("light", "dark") else "light"
        if solid is not None:
            self._solid_panels = solid
        self._palette = get_palette(self._theme_mode, solid=self._solid_panels)
        self.setStyleSheet(build_stylesheet(self._palette))

        self._canvas.set_palette_tokens(self._palette)
        for panel in (self._top_bar, self._drop_card, self._filter_bar, self._bottom_dock):
            panel.set_palette_tokens(self._palette)
        self._top_fade.set_palette_tokens(self._palette)
        self._bot_fade.set_palette_tokens(self._palette)
        self._grid_view.set_palette_tokens(self._palette)
        self._inspector.set_palette_tokens(self._palette)
        self._chk_grayscale_bw.set_palette_tokens(self._palette)

        p = self._palette
        self._btn_home.setIcon(make_glyph_icon("back", p.ink_primary, 15))
        self._btn_open.setIcon(make_glyph_icon("open", p.primary_fg, 16))
        self._btn_landing_open.setIcon(make_glyph_icon("open", p.primary_fg, 16))
        self._btn_sample.setIcon(make_glyph_icon("spark", p.ink_primary, 16))
        self._btn_about.setIcon(make_glyph_icon("info", p.ink_primary, 16))
        self._btn_copy_color.setIcon(make_glyph_icon("copy", p.ink_secondary, 15))
        self._btn_copy_bw.setIcon(make_glyph_icon("copy", p.ink_secondary, 15))
        self._btn_save_both.setIcon(make_glyph_icon("export", p.primary_fg, 16))
        self._btn_glass_mode.setText("Solid" if self._solid_panels else "Glass")
        if self._theme_mode == "light":
            self._btn_theme.setText("Dark")
            self._btn_theme.setIcon(make_glyph_icon("moon", p.ink_primary, 16))
        else:
            self._btn_theme.setText("Light")
            self._btn_theme.setIcon(make_glyph_icon("sun", p.ink_primary, 16))

        # Sync native Windows 11 DWM Acrylic see-through blur & Light/Dark OS titlebar
        acrylic_active = apply_native_acrylic_backdrop(
            int(self.winId()),
            enabled=(self._native_acrylic and not self._solid_panels),
            dark=(self._theme_mode == "dark"),
        )
        self._canvas.set_native_acrylic(acrylic_active)
        self._top_fade.set_fade_enabled(not acrylic_active)
        self._bot_fade.set_fade_enabled(not acrylic_active)

        # Refresh active selected page badge with new palette colors
        if self._summary is not None and self._selected_page_index is not None:
            self._inspector.set_selected_page(self._summary.pages[self._selected_page_index])

    def toggle_solid_panels(self) -> None:
        self.apply_theme(self._theme_mode, solid=not self._solid_panels)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        acrylic_active = apply_native_acrylic_backdrop(
            int(self.winId()),
            enabled=(self._native_acrylic and not self._solid_panels),
            dark=(self._theme_mode == "dark"),
        )
        self._canvas.set_native_acrylic(acrylic_active)
        self._top_fade.set_fade_enabled(not acrylic_active)
        self._bot_fade.set_fade_enabled(not acrylic_active)

    def go_home(self) -> None:
        """Navigate back to the clean Home / Dropzone landing view."""
        self._stack.setCurrentIndex(0)
        self._btn_home.setVisible(False)
        if self._analysis is not None:
            self._btn_resume.setText(f"Resume: {self._analysis.pdf_path.name[:24]}")
            self._btn_resume.setVisible(True)
        else:
            self._btn_resume.setVisible(False)

    def return_to_workbench(self) -> None:
        """Return from Home back to the currently analyzed document."""
        if self._analysis is not None:
            self._stack.setCurrentIndex(1)
            self._btn_home.setVisible(True)
            self._btn_resume.setVisible(False)

    def toggle_theme(self) -> None:
        self.apply_theme("dark" if self._theme_mode == "light" else "light")

    # ── Native Drag & Drop ──────────────────────────────────────────────────
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf"):
                self.open_pdf(Path(url.toLocalFile()))
                event.acceptProposedAction()
                return
        event.ignore()

    # ── Document Loading & Multi-Core Analysis ──────────────────────────────
    def browse_pdf(self) -> None:
        start_dir = str(self._analysis.pdf_path.parent) if self._analysis else str(Path.home())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select PDF Document",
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

        self._btn_open.setEnabled(False)
        self._btn_landing_open.setEnabled(False)
        self._btn_sample.setEnabled(False)
        self._btn_save_color.setEnabled(False)
        self._btn_save_bw.setEnabled(False)
        self._btn_save_both.setEnabled(False)
        self._btn_open_folder.setVisible(False)

        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._lbl_progress.setText(f"Scanning '{pdf_path.name}' across CPU cores...")
        self._progress_row.setVisible(True)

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
        pct = int((current / max(total, 1)) * 100)
        self._progress_bar.setValue(pct)
        self._lbl_progress.setText(f"Scanning page {current} of {total}...")

    def _on_password_required(self, pdf_path_str: str) -> None:
        self._restore_idle_controls()
        pwd, ok = QInputDialog.getText(
            self,
            "Password-Protected PDF",
            f"Enter password to unlock '{Path(pdf_path_str).name}':",
            QLineEdit.EchoMode.Password,
        )
        if ok and pwd:
            self.open_pdf(Path(pdf_path_str), password=pwd)

    def _on_scan_cancelled(self) -> None:
        self._restore_idle_controls()
        self._show_toast("Scan cancelled.")

    def _on_scan_failed(self, err_msg: str) -> None:
        self._restore_idle_controls()
        QMessageBox.critical(self, "PDF Analysis Error", f"Could not analyze PDF:\n{err_msg}")

    def _on_scan_finished(self, result: AnalysisResult) -> None:
        self._analysis = result
        self._overrides.clear()
        self._selected_page_index = 0 if result.total_pages > 0 else None
        self._restore_idle_controls()

        self._lbl_doc_meta.setText(
            f"{result.pdf_path.name}  •  {result.total_pages} pages  •  scanned in {result.elapsed_sec:.2f}s"
        )
        self._stack.setCurrentIndex(1)
        self._btn_home.setVisible(True)
        self._btn_resume.setVisible(False)
        self._reclassify(reset_model=True)

        if result.total_pages > 0:
            self._select_page_in_grid(0)

    def _restore_idle_controls(self) -> None:
        self._progress_row.setVisible(False)
        self._btn_open.setEnabled(True)
        self._btn_landing_open.setEnabled(True)
        self._btn_sample.setEnabled(True)
        if self._summary is not None:
            self._update_export_buttons()

    # ── Instant (<2ms) Re-Classification & Manual Overrides ─────────────────
    def _reclassify(self, *, reset_model: bool = False) -> None:
        if self._analysis is None:
            return
        settings: DetectionSettings = self._inspector.current_settings
        summary = classify_pages(
            self._analysis.pages,
            settings,
            is_double_sided=self._inspector.is_double_sided,
            overrides=self._overrides,
        )
        self._summary = summary

        if reset_model:
            self._grid_model.set_document(self._analysis.pages, summary)
        else:
            self._grid_model.update_summary(summary)

        # Update filter tab counts
        counts = {
            "all": summary.total_pages,
            "color": len(summary.color_pages),
            "bw": len(summary.bw_pages),
            "paired": len(summary.paired_pages),
            "manual": len(summary.manual_pages),
        }
        labels = {
            "all": "All",
            "color": "Color",
            "bw": "B&&W",
            "paired": "Paired",
            "manual": "Manual",
        }
        for key, btn in self._filter_buttons.items():
            btn.setText(f"{labels[key]} ({counts[key]})")

        # Update bottom summary readout
        sheet_word = "duplex sheets" if summary.is_double_sided else "sheets"
        self._lbl_summary.setText(
            f"Color: {len(summary.color_pages)} pages ({summary.color_sheets} {sheet_word})   •   "
            f"B&W: {len(summary.bw_pages)} pages ({summary.bw_sheets} {sheet_word})"
        )
        c_rng = summary.color_ranges_text
        b_rng = summary.bw_ranges_text
        if len(c_rng) > 42:
            c_rng = c_rng[:39] + "..."
        if len(b_rng) > 42:
            b_rng = b_rng[:39] + "..."
        self._lbl_ranges_hint.setText(f"Color: {c_rng}   |   B&W: {b_rng}")

        self._update_export_buttons()

        if self._selected_page_index is not None and self._selected_page_index < summary.total_pages:
            self._inspector.set_selected_page(summary.pages[self._selected_page_index])
            self._request_page_preview(self._selected_page_index)

    def _update_export_buttons(self) -> None:
        if self._summary is None:
            for b in (self._btn_save_color, self._btn_save_bw, self._btn_save_both):
                b.setEnabled(False)
            return
        has_color = len(self._summary.color_pages) > 0
        has_bw = len(self._summary.bw_pages) > 0
        self._btn_save_color.setEnabled(has_color)
        self._btn_save_color.setToolTip("" if has_color else "No color pages detected")
        self._btn_save_bw.setEnabled(has_bw)
        self._btn_save_bw.setToolTip("" if has_bw else "No B&W pages detected")
        self._btn_save_both.setEnabled(has_color or has_bw)
        self._btn_copy_color.setEnabled(has_color)
        self._btn_copy_bw.setEnabled(has_bw)

    def set_filter_mode(self, mode: str) -> None:
        self._grid_model.set_filter(mode)
        for key, btn in self._filter_buttons.items():
            btn.setProperty("active", "true" if key == mode else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if self._selected_page_index is not None:
            row = self._grid_model.row_for_page(self._selected_page_index)
            if row >= 0:
                self._grid_view.setCurrentIndex(self._grid_model.index(row, 0))

    def _select_page_in_grid(self, page_index: int) -> None:
        row = self._grid_model.row_for_page(page_index)
        if row >= 0:
            self._grid_view.setCurrentIndex(self._grid_model.index(row, 0))
        self._on_page_selected(page_index)

    def _on_page_selected(self, page_index: int) -> None:
        if self._summary is None or page_index < 0 or page_index >= self._summary.total_pages:
            return
        self._selected_page_index = page_index
        self._inspector.set_selected_page(self._summary.pages[page_index])
        self._request_page_preview(page_index)

    def _on_settings_changed(self, _settings: DetectionSettings) -> None:
        self._reclassify(reset_model=False)

    def _on_duplex_changed(self, _checked: bool) -> None:
        self._reclassify(reset_model=False)

    def _on_highlight_toggled(self, _checked: bool) -> None:
        if self._selected_page_index is not None:
            self._request_page_preview(self._selected_page_index)

    def toggle_page_override(self, page_index: int) -> None:
        if self._summary is None or page_index < 0 or page_index >= self._summary.total_pages:
            return
        cls = self._summary.pages[page_index]
        target_is_color = not cls.final_is_color
        # If target matches raw auto state (and no duplex forcing), clear override cleanly
        if target_is_color == cls.raw_is_color and not (
            self._summary.is_double_sided and cls.paired_with is not None and not target_is_color
        ):
            self._overrides.pop(page_index, None)
        else:
            self._overrides[page_index] = target_is_color
        self._reclassify(reset_model=False)
        self._show_toast(
            f"Page {page_index + 1} set to {'Color' if target_is_color else 'B&W'}."
        )

    def set_page_override(self, page_index: int, value: bool | None) -> None:
        if value is None:
            self._overrides.pop(page_index, None)
            self._show_toast(f"Page {page_index + 1} reset to Auto.")
        else:
            self._overrides[page_index] = bool(value)
            self._show_toast(f"Page {page_index + 1} forced to {'Color' if value else 'B&W'}.")
        self._reclassify(reset_model=False)

    def reset_all_overrides(self) -> None:
        if not self._overrides:
            return
        self._overrides.clear()
        self._reclassify(reset_model=False)
        self._show_toast("Cleared all manual page overrides.")

    # ── Async High-Res Page Preview & Heatmap ───────────────────────────────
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

    def _on_preview_ready(
        self,
        req_id: int,
        page_index: int,
        png_bytes: bytes,
        _color_frac: float,
    ) -> None:
        if req_id != self._preview_req_id or page_index != self._selected_page_index:
            return
        self._inspector.set_preview_png(png_bytes)

    # ── Copy Ranges & Background Export ─────────────────────────────────────
    def copy_ranges(self, bucket: str) -> None:
        if self._summary is None:
            return
        text = self._summary.color_ranges_text if bucket == "color" else self._summary.bw_ranges_text
        if text == "None":
            self._show_toast(f"No {'Color' if bucket == 'color' else 'B&W'} pages to copy.")
            return
        QApplication.clipboard().setText(text)
        label = "Color" if bucket == "color" else "B&W"
        self._show_toast(f"Copied {label} print ranges: {text}")

    def _start_export_dialog(self, save_color: bool, save_bw: bool) -> None:
        if self._analysis is None or self._summary is None:
            return
        if self._export_runner is not None and self._export_runner.is_running:
            return

        src_dir = str(self._analysis.pdf_path.parent)
        stem = self._analysis.pdf_path.stem
        color_out: Path | None = None
        bw_out: Path | None = None

        if save_color and save_bw:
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
                    "The following files already exist in this folder:\n\n"
                    + "\n".join(f"• {name}" for name in existing)
                    + "\n\nOverwrite them?",
                )
                if ans != QMessageBox.StandardButton.Yes:
                    return
        elif save_color:
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                "Save Color Pages PDF",
                str(Path(src_dir) / f"{stem}_color.pdf"),
                "PDF Documents (*.pdf)",
            )
            if not chosen:
                return
            color_out = Path(chosen)
        elif save_bw:
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                "Save B&W Pages PDF",
                str(Path(src_dir) / f"{stem}_bw.pdf"),
                "PDF Documents (*.pdf)",
            )
            if not chosen:
                return
            bw_out = Path(chosen)

        self.start_export(color_out=color_out, bw_out=bw_out)

    def start_export(self, *, color_out: Path | None, bw_out: Path | None) -> None:
        if self._analysis is None or self._summary is None:
            return
        self._btn_save_color.setEnabled(False)
        self._btn_save_bw.setEnabled(False)
        self._btn_save_both.setEnabled(False)
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._lbl_progress.setText("Exporting PDF files...")
        self._progress_row.setVisible(True)

        runner = ExportRunner(
            self._analysis.pdf_path,
            self._summary,
            color_output_path=color_out,
            bw_output_path=bw_out,
            convert_bw_to_grayscale=self._chk_grayscale_bw.isChecked(),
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
        self._progress_bar.setValue(int((current / max(total, 1)) * 100))
        self._lbl_progress.setText(f"{message} ({current}/{total})")

    def _on_export_finished(self, result: ExportResult) -> None:
        self._progress_row.setVisible(False)
        self._update_export_buttons()

        written: list[str] = []
        target_dir: Path | None = None
        if result.color_path is not None:
            written.append(f"Color ({result.color_page_count}p): {result.color_path.name}")
            target_dir = result.color_path.parent
        if result.bw_path is not None:
            gs_note = (
                f", {result.grayscale_converted_pages} converted to true grayscale"
                if result.grayscale_converted_pages > 0
                else ""
            )
            written.append(f"B&W ({result.bw_page_count}p{gs_note}): {result.bw_path.name}")
            target_dir = result.bw_path.parent

        if target_dir is not None:
            self._last_export_dir = target_dir
            self._btn_open_folder.setVisible(True)

        summary_msg = "Exported " + "  •  ".join(written) if written else "No files were created."
        self._show_toast(summary_msg, duration_ms=7000)

    def _on_export_cancelled(self) -> None:
        self._progress_row.setVisible(False)
        self._update_export_buttons()
        self._show_toast("Export cancelled.")

    def _on_export_failed(self, err_msg: str) -> None:
        self._progress_row.setVisible(False)
        self._update_export_buttons()
        QMessageBox.critical(self, "Export Error", f"Failed to save PDF:\n{err_msg}")

    def _cancel_active_task(self) -> None:
        if self._scan_runner is not None:
            self._scan_runner.cancel()
        if self._export_runner is not None:
            self._export_runner.cancel()

    def _open_last_export_folder(self) -> None:
        if self._last_export_dir is not None and self._last_export_dir.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._last_export_dir)))

    def _show_toast(self, message: str, duration_ms: int = 4500) -> None:
        self._lbl_ranges_hint.setText(message)
        self._toast_timer.start(duration_ms)

    def _clear_toast(self) -> None:
        if self._summary is not None:
            c_rng = self._summary.color_ranges_text
            b_rng = self._summary.bw_ranges_text
            if len(c_rng) > 42:
                c_rng = c_rng[:39] + "..."
            if len(b_rng) > 42:
                b_rng = b_rng[:39] + "..."
            self._lbl_ranges_hint.setText(f"Color: {c_rng}   |   B&W: {b_rng}")

    def show_about_dialog(self) -> None:
        dlg = AboutGlassDialog(self._theme_mode, self, solid=self._solid_panels)
        dlg.exec()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._preview_timer.stop()
        self._cancel_active_task()
        for runner in (self._scan_runner, self._export_runner, self._preview_runner):
            if runner is not None:
                runner.wait(2.0)
        super().closeEvent(event)


def _detect_system_theme() -> str:
    app = QApplication.instance()
    if app is not None and hasattr(app, "styleHints"):
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
    return "light"


def run_app(argv: list[str] | None = None) -> int:
    """Launch the PySide6 Desktop Liquid Glass application."""
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(create_app_icon())

    win = PDFSeparatorWindow(initial_theme=_detect_system_theme())
    win.show()

    # Optional CLI file argument: `python gui.py path/to/file.pdf`
    args = argv if argv is not None else sys.argv[1:]
    for arg in args:
        if not arg.startswith("-") and arg.lower().endswith(".pdf"):
            candidate = Path(arg)
            if candidate.exists():
                QTimer.singleShot(50, lambda p=candidate: win.open_pdf(p))
                break

    return app.exec()
