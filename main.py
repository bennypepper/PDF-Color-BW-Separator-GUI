"""Top-level CLI launcher and backwards-compatible core API shim."""

from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path

# Allow running directly via `python main.py` without installing the package first.
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from pdf_separator.cli import main as cli_main  # noqa: E402
from pdf_separator.engine import (  # noqa: E402
    analyze_pdf,
    classify_pages,
    export_split_pdfs,
    is_color_image_array,
)
from pdf_separator.presets import DetectionSettings  # noqa: E402


def analyze_pdf_color_pages(
    input_pdf_path: str | Path,
    saturation_threshold: float = 0.24,
    color_fraction_threshold: float = 0.001,
    max_workers: int | None = None,
    min_chroma: int = 20,
) -> tuple[int, list[int]]:
    """Backwards-compatible helper returning (total_pages, sorted_0_indexed_color_pages)."""
    analysis = analyze_pdf(
        input_pdf_path,
        render_thumbnails=False,
        max_workers=max_workers,
    )
    settings = DetectionSettings(
        saturation_threshold=saturation_threshold,
        min_chroma=min_chroma,
        color_fraction_threshold=color_fraction_threshold,
    )
    summary = classify_pages(analysis.pages, settings, is_double_sided=False)
    return summary.total_pages, summary.color_pages


def split_pdf(
    input_pdf_path: str | Path,
    output_color_pdf_path: str | Path,
    output_bw_pdf_path: str | Path,
    is_double_sided_printing: bool = True,
    saturation_threshold: float = 0.24,
    color_fraction_threshold: float = 0.001,
    min_chroma: int = 20,
    convert_bw_to_grayscale: bool = False,
) -> None:
    """Backwards-compatible helper to scan and split a PDF into color and B&W output files."""
    analysis = analyze_pdf(input_pdf_path, render_thumbnails=False)
    settings = DetectionSettings(
        saturation_threshold=saturation_threshold,
        min_chroma=min_chroma,
        color_fraction_threshold=color_fraction_threshold,
    )
    summary = classify_pages(
        analysis.pages,
        settings,
        is_double_sided=is_double_sided_printing,
    )
    export_split_pdfs(
        input_pdf_path,
        summary,
        color_output_path=output_color_pdf_path,
        bw_output_path=output_bw_pdf_path,
        convert_bw_to_grayscale=convert_bw_to_grayscale,
        page_telemetries=analysis.pages,
    )


__all__ = [
    "analyze_pdf",
    "analyze_pdf_color_pages",
    "classify_pages",
    "export_split_pdfs",
    "is_color_image_array",
    "split_pdf",
]


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(cli_main())
