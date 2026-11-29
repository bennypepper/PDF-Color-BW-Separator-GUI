"""Headless Qt (offscreen) GUI integration tests for the redesigned Desktop Liquid Glass UI."""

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


def test_gui_redesign_home_workspace_tabs_review_presets_settings_and_export(
    qapp,
    tmp_path: Path,
) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "gui_sample.pdf")
    win = PDFSeparatorWindow(initial_theme="light")
    win.show()
    _pump(60)

    # Clean Home screen: zero document chrome or recent row before opening a file
    assert win._stack.currentIndex() == 0
    assert not win._recent_box.isVisible()

    # Load analyzed synthetic PDF
    analysis = analyze_pdf(pdf_path, render_thumbnails=True, max_workers=1)
    win._on_scan_finished(analysis)
    _pump(120)

    assert win._stack.currentIndex() == 1
    assert win._grid.row_count() == 6
    assert win._summary is not None
    assert win._summary.color_pages == [0, 1]

    # Switch to Document tab & test Low / Balanced / High presets
    win._inspector.show_tab("doc")
    win._inspector._on_preset_selected("high")
    _pump(60)
    assert win._summary.color_pages == [0, 1, 4, 5]

    # Turn two-sided printing OFF
    win._inspector._sw_duplex.setChecked(False)
    _pump(60)
    assert win._summary.color_pages == [1, 4]

    # Page override via Page inspector (Auto | Color | B&W)
    win._inspector.show_tab("page")
    win.set_page_override(4, False)
    _pump(60)
    assert win._summary.color_pages == [1]
    assert win._summary.manual_pages == [4]

    # Primary & secondary filters
    win.set_filter_mode("color")
    assert win._grid.row_count() == 1
    win.set_filter_mode("edited")
    assert win._grid.row_count() == 1
    win.set_filter_mode("all")
    assert win._grid.row_count() == 6

    # Copy page ranges to clipboard
    win.copy_ranges("color")
    assert QApplication.clipboard().text() == "2"

    # Settings: Dark theme, macOS 27 Glass tint slider, Reduce transparency
    win.set_theme_preference("dark")
    assert win._tokens.mode == "dark"
    win.set_glass_tint(0.55)
    assert win._glass_tint == pytest.approx(0.55)
    win.set_reduce_transparency(True)
    assert win._solid_panels is True
    win.set_reduce_transparency(False)

    # Toggle floating Inspector hidden & shown
    win.toggle_inspector()
    assert not win._inspector_open
    win.toggle_inspector()
    assert win._inspector_open

    # Home screen shows clean Recent row with Resume and zero document toolbar
    win.go_home()
    assert win._stack.currentIndex() == 0
    assert win._recent_box.isVisible()
    win.return_to_workbench()
    assert win._stack.currentIndex() == 1

    # Highlight color + background export with true grayscale B&W
    win._inspector._sw_highlight.setChecked(True)
    _pump(120)
    c_out = tmp_path / "gui_color.pdf"
    b_out = tmp_path / "gui_bw.pdf"
    win.start_export(color_out=c_out, bw_out=b_out, convert_grayscale=True)
    for _ in range(40):
        _pump(50)
        if win._export_runner is None:
            break

    assert c_out.exists()
    assert b_out.exists()

    # Reset defaults restores Balanced
    win._inspector.reset_defaults()
    assert win._inspector.current_settings == PRESET_BY_KEY["balanced"].settings

    win.close()
    _pump(50)
