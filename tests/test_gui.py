"""Headless Qt (offscreen) GUI integration tests for PDF Color & B&W Separator."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication
from tests.test_engine import _create_synthetic_pdf

from pdf_separator.engine import analyze_pdf
from pdf_separator.gui.main_window import PDFSeparatorWindow
from pdf_separator.presets import PRESET_BY_KEY


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _pump(ms: int = 80) -> None:
    from PySide6.QtTest import QTest

    QTest.qWait(ms)
    QCoreApplication.processEvents()


def test_gui_landing_workbench_presets_overrides_theme_and_export(qapp, tmp_path: Path) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "gui_sample.pdf")
    win = PDFSeparatorWindow(initial_theme="light")
    win.show()
    _pump(60)

    # Starts on landing dropzone (page 0)
    assert win._stack.currentIndex() == 0

    # Feed analyzed document directly (avoids multiprocessing overhead inside headless test)
    analysis = analyze_pdf(pdf_path, render_thumbnails=True, max_workers=1)
    win._on_scan_finished(analysis)
    _pump(120)

    assert win._stack.currentIndex() == 1
    assert win._grid_model.rowCount() == 6
    assert win._summary is not None
    assert win._summary.color_pages == [0, 1]  # Duplex default pairs p1 + p2

    # Instant preset switch to High catches pastel p5 (idx 4) + its duplex back p6 (idx 5)
    win._inspector._on_preset_selected("high")
    _pump(60)
    assert win._summary.color_pages == [0, 1, 4, 5]

    # Switching duplex off drops paired pages instantly
    win._inspector._chk_duplex.setChecked(False)
    _pump(60)
    assert win._summary.color_pages == [1, 4]

    # Manual override toggle on page 5 (idx 4) flips it to B&W
    win.toggle_page_override(4)
    _pump(60)
    assert win._summary.color_pages == [1]
    assert win._summary.manual_pages == [4]

    # Filter tabs filter the virtualized thumbnail grid accurately
    win.set_filter_mode("color")
    assert win._grid_model.rowCount() == 1
    win.set_filter_mode("manual")
    assert win._grid_model.rowCount() == 1
    win.set_filter_mode("all")
    assert win._grid_model.rowCount() == 6

    # Copy print ranges to clipboard
    win.copy_ranges("color")
    assert QApplication.clipboard().text() == "2"

    # Toggle Light -> Dark Liquid Glass theme & Solid Panels accessibility fallback
    win.toggle_theme()
    assert win._theme_mode == "dark"
    win.toggle_solid_panels()
    assert win._solid_panels is True
    win.toggle_solid_panels()
    assert win._solid_panels is False
    win._inspector._chk_highlight.setChecked(True)
    _pump(150)

    # Export split PDFs via background worker with True Grayscale B&W enabled
    win._chk_grayscale_bw.setChecked(True)
    c_out = tmp_path / "gui_color.pdf"
    b_out = tmp_path / "gui_bw.pdf"
    win.start_export(color_out=c_out, bw_out=b_out)
    for _ in range(40):
        _pump(50)
        if win._export_runner is None:
            break

    assert c_out.exists()
    assert b_out.exists()
    assert win._btn_open_folder.isVisible()

    # Back / Home button returns cleanly to landing with Resume option, and returns to workbench
    assert win._btn_home.isVisible()
    win.go_home()
    assert win._stack.currentIndex() == 0
    assert win._btn_resume.isVisible()
    win.return_to_workbench()
    assert win._stack.currentIndex() == 1
    assert win._btn_home.isVisible()

    # Reset defaults restores Balanced preset
    win._inspector.reset_defaults()
    assert win._inspector.current_settings == PRESET_BY_KEY["balanced"].settings

    win.close()
    _pump(50)
