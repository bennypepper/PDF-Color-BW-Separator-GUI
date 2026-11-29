"""Unit tests for the multi-core PDF color detection, telemetry, and export engine."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pymupdf as fitz
import pytest

from pdf_separator.engine import (
    PasswordRequiredError,
    analyze_pdf,
    classify_pages,
    compute_chroma_sat_histogram,
    export_split_pdfs,
    format_page_ranges,
    is_color_image_array,
    render_page_preview,
)
from pdf_separator.presets import PRESET_BY_KEY, DetectionSettings


def _create_synthetic_pdf(path: Path, *, password: str | None = None) -> Path:
    """Create a 6-page PDF with known ground-truth color & B&W content:
    p1 (idx 0): Pure B&W text
    p2 (idx 1): Vibrant red/blue chart (COLOR under all presets)
    p3 (idx 2): Pure B&W text (paired back? No, idx 2 is front of sheet 2)
    p4 (idx 3): Pure B&W text with near-black JPEG-like RGB(5,2,2) dark noise (B&W)
    p5 (idx 4): Soft pastel highlight only (COLOR under High, B&W under Strict)
    p6 (idx 5): Pure B&W text
    """
    doc = fitz.open()

    # Page 1 (idx 0): Pure B&W
    p1 = doc.new_page(width=400, height=560)
    p1.insert_text((40, 80), "Chapter 1: Monochrome Text Only", fontsize=16, color=(0, 0, 0))

    # Page 2 (idx 1): Vivid Color chart
    p2 = doc.new_page(width=400, height=560)
    p2.insert_text((40, 60), "Figure 1: Sales Chart", fontsize=14, color=(0, 0, 0))
    p2.draw_rect(fitz.Rect(40, 100, 180, 260), fill=(0.88, 0.14, 0.22), color=None)
    p2.draw_rect(fitz.Rect(200, 140, 340, 260), fill=(0.12, 0.45, 0.88), color=None)

    # Page 3 (idx 2): Pure B&W
    p3 = doc.new_page(width=400, height=560)
    p3.insert_text((40, 80), "Page 3 grayscale notes.", fontsize=14, color=(0.15, 0.15, 0.15))

    # Page 4 (idx 3): Near-black RGB(5,2,2) rectangle simulating JPEG dark compression fringe
    p4 = doc.new_page(width=400, height=560)
    p4.draw_rect(fitz.Rect(40, 100, 340, 340), fill=(5 / 255, 2 / 255, 2 / 255), color=None)

    # Page 5 (idx 4): Soft pastel tint (RGB 250, 224, 224 -> chroma 26, sat ~0.104? Make RGB 248, 206, 206 -> chroma 42, sat 0.169)
    p5 = doc.new_page(width=400, height=560)
    p5.draw_rect(fitz.Rect(60, 120, 320, 220), fill=(248 / 255, 206 / 255, 206 / 255), color=None)

    # Page 6 (idx 5): Pure B&W
    p6 = doc.new_page(width=400, height=560)
    p6.insert_text((40, 80), "Final monochrome appendix.", fontsize=14, color=(0, 0, 0))

    if password:
        doc.save(
            str(path),
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password + "_owner",
        )
    else:
        doc.save(str(path))
    doc.close()
    return path


def test_chroma_floor_eliminates_near_black_jpeg_false_positives() -> None:
    near_black = np.full((120, 120, 3), [4, 1, 1], dtype=np.uint8)
    assert is_color_image_array(near_black) is False

    warm_paper = np.full((120, 120, 3), [252, 248, 240], dtype=np.uint8)
    assert is_color_image_array(warm_paper) is False

    vivid_blue = np.full((120, 120, 3), [255, 255, 255], dtype=np.uint8)
    vivid_blue[10:25, 10:25] = [26, 115, 232]
    assert is_color_image_array(vivid_blue) is True


def test_histogram_and_direct_array_classification_parity() -> None:
    rng = np.random.default_rng(42)
    img = rng.integers(0, 256, size=(80, 80, 3), dtype=np.uint8)
    hist, _, _, total = compute_chroma_sat_histogram(img)
    for preset in PRESET_BY_KEY.values():
        s = preset.settings
        direct = is_color_image_array(
            img,
            saturation_threshold=s.saturation_threshold,
            color_fraction_threshold=s.color_fraction_threshold,
            min_chroma=s.min_chroma,
        )
        c_idx = s.min_chroma // 4
        s_idx = int(round(s.saturation_threshold * 50))
        from_hist = (int(hist[c_idx:, s_idx:].sum()) / total) > s.color_fraction_threshold
        assert direct == from_hist


def test_format_page_ranges_compact() -> None:
    assert format_page_ranges([]) == "None"
    assert format_page_ranges([0]) == "1"
    assert format_page_ranges([0, 1, 2, 3, 5, 6, 9]) == "1-4, 6-7, 10"
    assert format_page_ranges([2, 0, 1, 2]) == "1-3"


def test_synthetic_pdf_presets_duplex_and_manual_overrides(tmp_path: Path) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "sample.pdf")
    analysis = analyze_pdf(pdf_path, render_thumbnails=True, max_workers=1)
    assert analysis.total_pages == 6
    assert all(len(p.thumbnail_png) > 0 for p in analysis.pages)

    # Balanced single-sided: only page 2 (idx 1) is color; page 4 near-black noise & page 5 pastel are B&W
    bal_single = classify_pages(analysis.pages, PRESET_BY_KEY["balanced"].settings, is_double_sided=False)
    assert bal_single.color_pages == [1]
    assert bal_single.bw_pages == [0, 2, 3, 4, 5]

    # Balanced double-sided: page 2 (idx 1) pulls its sheet front page 1 (idx 0) as paired
    bal_duplex = classify_pages(analysis.pages, PRESET_BY_KEY["balanced"].settings, is_double_sided=True)
    assert bal_duplex.color_pages == [0, 1]
    assert bal_duplex.paired_pages == [0]
    assert bal_duplex.pages[0].paired_with == 1
    assert bal_duplex.color_sheets == 1
    assert bal_duplex.bw_sheets == 2

    # High sensitivity catches pastel page 5 (idx 4) too!
    high_single = classify_pages(analysis.pages, PRESET_BY_KEY["high"].settings, is_double_sided=False)
    assert high_single.color_pages == [1, 4]

    # Manual override: forcing page 2 (idx 1) to B&W releases paired page 1 (idx 0) back to B&W too!
    ov_summary = classify_pages(
        analysis.pages,
        PRESET_BY_KEY["balanced"].settings,
        is_double_sided=True,
        overrides={1: False},
    )
    assert ov_summary.color_pages == []
    assert ov_summary.bw_pages == [0, 1, 2, 3, 4, 5]
    assert ov_summary.manual_pages == [1]


def test_export_split_pdfs_guards_empty_and_true_grayscale(tmp_path: Path) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "doc.pdf")
    analysis = analyze_pdf(pdf_path, render_thumbnails=False, max_workers=1)

    # Guard against overwriting source PDF
    summary = classify_pages(analysis.pages, PRESET_BY_KEY["balanced"].settings, is_double_sided=False)
    with pytest.raises(ValueError, match="overwrite"):
        export_split_pdfs(pdf_path, summary, color_output_path=pdf_path)

    # Force page 2 (vivid color) into B&W + enable convert_bw_to_grayscale=True
    forced_bw_summary = classify_pages(
        analysis.pages,
        PRESET_BY_KEY["balanced"].settings,
        is_double_sided=False,
        overrides={1: False},
    )
    c_out = tmp_path / "out_color.pdf"
    b_out = tmp_path / "out_bw.pdf"
    res = export_split_pdfs(
        pdf_path,
        forced_bw_summary,
        color_output_path=c_out,
        bw_output_path=b_out,
        convert_bw_to_grayscale=True,
        page_telemetries=analysis.pages,
    )
    # Empty color bucket must NOT create a bogus file or claim it was written
    assert res.color_path is None
    assert not c_out.exists()
    assert res.skipped_messages
    assert res.bw_path == b_out
    assert b_out.exists()
    assert res.bw_page_count == 6
    assert res.grayscale_converted_pages >= 2  # vivid page 2 + pastel page 5

    # Verify exported B&W PDF actually has ZERO color pages even under High sensitivity!
    bw_recheck = analyze_pdf(b_out, render_thumbnails=False, max_workers=1)
    bw_recheck_sum = classify_pages(
        bw_recheck.pages,
        PRESET_BY_KEY["high"].settings,
        is_double_sided=False,
    )
    assert bw_recheck_sum.color_pages == []


def test_encrypted_pdf_handling(tmp_path: Path) -> None:
    enc_path = _create_synthetic_pdf(tmp_path / "secret.pdf", password="open-sesame")
    with pytest.raises(PasswordRequiredError):
        analyze_pdf(enc_path, render_thumbnails=False, max_workers=1)

    unlocked = analyze_pdf(enc_path, password="open-sesame", render_thumbnails=False, max_workers=1)
    assert unlocked.total_pages == 6


def test_near_threshold_review_detection(tmp_path: Path) -> None:
    """Pages with color in [0.5*limit, limit) are flagged as needs_review."""
    doc = fitz.open()
    p1 = doc.new_page(width=400, height=560)
    # Small vivid blue rectangle covering ~0.07% of page area (below 0.10% limit, above 0.05%)
    p1.draw_rect(fitz.Rect(40, 40, 56, 50), fill=(0.08, 0.42, 0.90), color=None)
    path = tmp_path / "near_thresh.pdf"
    doc.save(str(path))
    doc.close()

    analysis = analyze_pdf(path, render_thumbnails=False, max_workers=1)
    summary = classify_pages(
        analysis.pages,
        PRESET_BY_KEY["balanced"].settings,
        is_double_sided=False,
    )
    assert summary.color_pages == []
    assert summary.review_pages == [0]
    assert summary.pages[0].needs_review is True
    assert summary.pages[0].badge_kind == "review"


def test_render_page_preview_and_heatmap_overlay(tmp_path: Path) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "preview.pdf")
    s = DetectionSettings()
    png_plain, w1, h1, frac1 = render_page_preview(pdf_path, 1, s, highlight_color_pixels=False)
    png_heat, w2, h2, frac2 = render_page_preview(pdf_path, 1, s, highlight_color_pixels=True)
    assert w1 == w2 > 100 and h1 == h2 > 100
    assert frac1 == pytest.approx(frac2)
    assert frac1 > 0.05
    assert png_plain != png_heat
