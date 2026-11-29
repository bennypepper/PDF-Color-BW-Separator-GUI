"""Thread-safe, multi-core PDF color detection, instant reclassification, and export engine."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pymupdf as fitz

from pdf_separator.presets import DetectionSettings

CHROMA_BINS = 64  # bin k covers chroma [4*k, 4*k + 3] for 0..255
SAT_BINS = 50  # bin j covers saturation [0.02*j, 0.02*(j+1)), bin 49 includes 1.0
SCAN_DPI = 96
THUMB_MAX_WIDTH = 200
GRAYSCALE_EXPORT_DPI = 240

# MuPDF's C context is not thread-safe across threads in the same process.
# Multi-core scanning uses ProcessPoolExecutor (separate processes); in-process
# calls (preview rendering, export, small scans) serialize through this lock.
_FITZ_LOCK = threading.RLock()


class PasswordRequiredError(RuntimeError):
    """Raised when a PDF is encrypted and requires a valid password."""


class AnalysisCancelledError(RuntimeError):
    """Raised when an in-progress PDF analysis or export is cancelled."""


@dataclass
class PageTelemetry:
    """Compact per-page metrics cached once during scan for instant (<2ms) re-tuning."""

    page_index: int  # 0-indexed
    width_pt: float
    height_pt: float
    total_pixels: int
    peak_chroma: int
    peak_saturation: float
    histogram: np.ndarray  # shape (64, 50), dtype int32
    thumbnail_png: bytes

    def color_fraction(self, settings: DetectionSettings) -> float:
        """Compute exact fraction of pixels meeting both chroma floor and saturation threshold."""
        if self.total_pixels <= 0:
            return 0.0
        c_idx = max(0, min(CHROMA_BINS - 1, settings.min_chroma // 4))
        s_idx = max(0, min(SAT_BINS - 1, int(round(settings.saturation_threshold * SAT_BINS))))
        count = int(self.histogram[c_idx:, s_idx:].sum())
        return count / self.total_pixels

    def is_raw_color(self, settings: DetectionSettings) -> bool:
        """Return True if page exceeds color area fraction for the given settings."""
        return self.color_fraction(settings) > settings.color_fraction_threshold


@dataclass(frozen=True)
class PageClassification:
    """Resolved classification state for a single page."""

    page_index: int
    raw_is_color: bool
    color_fraction: float
    peak_chroma: int
    override: bool | None  # True = forced color, False = forced B&W, None = auto
    paired_with: int | None  # 0-indexed duplex partner if auto-paired into Color
    final_is_color: bool
    needs_review: bool = False  # True when near-threshold (50%..100% of color limit)

    @property
    def badge_kind(self) -> str:
        """Semantic badge identifier: 'color', 'bw', 'paired', 'review', 'manual_color', 'manual_bw'."""
        if self.override is True:
            return "manual_color"
        if self.override is False and not self.final_is_color:
            return "manual_bw"
        if self.paired_with is not None and not self.raw_is_color:
            return "paired"
        if self.needs_review:
            return "review"
        return "color" if self.final_is_color else "bw"


@dataclass
class AnalysisResult:
    """Complete scan output for a PDF document."""

    pdf_path: Path
    total_pages: int
    elapsed_sec: float
    pages: list[PageTelemetry]
    password: str | None = None


@dataclass
class ClassificationSummary:
    """Full document classification summary for a given settings + duplex + override state."""

    pages: list[PageClassification]
    color_pages: list[int]  # 0-indexed
    bw_pages: list[int]  # 0-indexed
    paired_pages: list[int]  # 0-indexed B&W pages pulled into Color due to duplex
    manual_pages: list[int]  # 0-indexed pages with user overrides
    is_double_sided: bool
    review_pages: list[int] = field(default_factory=list)  # 0-indexed near-threshold B&W pages

    @property
    def total_pages(self) -> int:
        return len(self.pages)

    @property
    def color_sheets(self) -> int:
        if not self.color_pages:
            return 0
        if not self.is_double_sided:
            return len(self.color_pages)
        return len({p // 2 for p in self.color_pages})

    @property
    def bw_sheets(self) -> int:
        if not self.bw_pages:
            return 0
        if not self.is_double_sided:
            return len(self.bw_pages)
        return len({p // 2 for p in self.bw_pages})

    @property
    def color_ranges_text(self) -> str:
        return format_page_ranges(self.color_pages)

    @property
    def bw_ranges_text(self) -> str:
        return format_page_ranges(self.bw_pages)


@dataclass
class ExportResult:
    """Actual files written during a PDF export operation."""

    color_path: Path | None = None
    bw_path: Path | None = None
    color_page_count: int = 0
    bw_page_count: int = 0
    grayscale_converted_pages: int = 0
    skipped_messages: list[str] = field(default_factory=list)


def compute_chroma_sat_histogram(
    pixels_rgb: np.ndarray,
) -> tuple[np.ndarray, int, float, int]:
    """Build exact 64x50 (chroma x saturation) joint histogram from a uint8 RGB array.

    Chroma bin k covers [4*k, 4*k + 3]. Saturation bin j covers [0.02*j, 0.02*(j+1)).
    Pixels with chroma < 4 are skipped because they are achromatic noise.
    """
    rgb = pixels_rgb[:, :, :3]
    total_pixels = int(rgb.shape[0] * rgb.shape[1])
    hist = np.zeros((CHROMA_BINS, SAT_BINS), dtype=np.int32)
    if total_pixels == 0:
        return hist, 0, 0.0, 0

    max_c = np.max(rgb, axis=2)
    min_c = np.min(rgb, axis=2)
    chroma = (max_c.astype(np.int32) - min_c.astype(np.int32))
    peak_chroma = int(chroma.max())

    if peak_chroma < 4:
        return hist, peak_chroma, 0.0, total_pixels

    mask = chroma >= 4
    c_vals = chroma[mask]
    m_vals = max_c[mask].astype(np.float32)
    sat_vals = c_vals.astype(np.float32) / m_vals
    peak_sat = float(sat_vals.max())

    c_bins = np.minimum(c_vals >> 2, CHROMA_BINS - 1)
    s_bins = np.minimum((sat_vals * SAT_BINS).astype(np.int32), SAT_BINS - 1)

    flat = c_bins * SAT_BINS + s_bins
    counts = np.bincount(flat, minlength=CHROMA_BINS * SAT_BINS)
    hist = counts.reshape((CHROMA_BINS, SAT_BINS)).astype(np.int32)
    return hist, peak_chroma, peak_sat, total_pixels


def is_color_image_array(
    pixels_uint8: np.ndarray,
    saturation_threshold: float = 0.24,
    color_fraction_threshold: float = 0.001,
    min_chroma: int = 20,
) -> bool:
    """Classify a uint8 RGB image array using calibrated chroma floor + saturation threshold.

    Uses exact same bin quantization as PageTelemetry so CLI, direct array calls,
    and instant GUI re-classification stay 100% consistent.
    """
    hist, _, _, total_pixels = compute_chroma_sat_histogram(pixels_uint8)
    if total_pixels <= 0:
        return False
    c_idx = max(0, min(CHROMA_BINS - 1, min_chroma // 4))
    s_idx = max(0, min(SAT_BINS - 1, int(round(saturation_threshold * SAT_BINS))))
    color_pixels = int(hist[c_idx:, s_idx:].sum())
    return (color_pixels / total_pixels) > color_fraction_threshold


def format_page_ranges(zero_indexed_pages: list[int]) -> str:
    """Convert sorted 0-indexed page numbers into compact 1-indexed print ranges.

    Example: [0, 1, 2, 3, 5, 6, 9] -> '1-4, 6-7, 10'
    """
    if not zero_indexed_pages:
        return "None"
    pages = sorted(set(zero_indexed_pages))
    ranges: list[str] = []
    start = prev = pages[0] + 1
    for p in pages[1:]:
        cur = p + 1
        if cur == prev + 1:
            prev = cur
        else:
            ranges.append(f"{start}-{prev}" if start != prev else str(start))
            start = prev = cur
    ranges.append(f"{start}-{prev}" if start != prev else str(start))
    return ", ".join(ranges)


def contiguous_ranges(zero_indexed_pages: list[int]) -> list[tuple[int, int]]:
    """Group sorted 0-indexed page numbers into inclusive (start, end) ranges."""
    if not zero_indexed_pages:
        return []
    pages = sorted(set(zero_indexed_pages))
    out: list[tuple[int, int]] = []
    start = prev = pages[0]
    for p in pages[1:]:
        if p == prev + 1:
            prev = p
        else:
            out.append((start, prev))
            start = prev = p
    out.append((start, prev))
    return out


def classify_pages(
    pages: list[PageTelemetry],
    settings: DetectionSettings,
    is_double_sided: bool = True,
    overrides: dict[int, bool] | None = None,
) -> ClassificationSummary:
    """Classify all pages instantaneously (<2ms) from cached PageTelemetry."""
    overrides = overrides or {}
    total = len(pages)
    raw_flags: list[bool] = []
    fractions: list[float] = []
    base_flags: list[bool] = []

    for telemetry in pages:
        frac = telemetry.color_fraction(settings)
        raw = frac > settings.color_fraction_threshold
        raw_flags.append(raw)
        fractions.append(frac)
        ov = overrides.get(telemetry.page_index)
        base_flags.append(ov if ov is not None else raw)

    paired_partner: dict[int, int] = {}
    if is_double_sided:
        for idx in range(total):
            if base_flags[idx]:
                partner = idx + 1 if idx % 2 == 0 else idx - 1
                # Only auto-pair if the partner itself was not explicitly forced B&W
                if (
                    0 <= partner < total
                    and not base_flags[partner]
                    and overrides.get(partner) is not False
                ):
                    paired_partner[partner] = idx

    classifications: list[PageClassification] = []
    color_pages: list[int] = []
    bw_pages: list[int] = []
    paired_pages: list[int] = []
    manual_pages: list[int] = []
    review_pages: list[int] = []

    thr = settings.color_fraction_threshold
    for idx, telemetry in enumerate(pages):
        ov = overrides.get(idx)
        partner = paired_partner.get(idx)
        final_col = base_flags[idx] or (partner is not None)
        is_review = (
            ov is None
            and not final_col
            and fractions[idx] > 0.0
            and fractions[idx] >= thr * 0.5
        )
        if ov is not None:
            manual_pages.append(idx)
        if partner is not None:
            paired_pages.append(idx)
        if is_review:
            review_pages.append(idx)
        if final_col:
            color_pages.append(idx)
        else:
            bw_pages.append(idx)

        classifications.append(
            PageClassification(
                page_index=idx,
                raw_is_color=raw_flags[idx],
                color_fraction=fractions[idx],
                peak_chroma=telemetry.peak_chroma,
                override=ov,
                paired_with=partner,
                final_is_color=final_col,
                needs_review=is_review,
            )
        )

    return ClassificationSummary(
        pages=classifications,
        color_pages=color_pages,
        bw_pages=bw_pages,
        paired_pages=paired_pages,
        manual_pages=manual_pages,
        is_double_sided=is_double_sided,
        review_pages=review_pages,
    )


def _analyze_page_from_doc(doc: fitz.Document, page_index: int, render_thumb: bool) -> PageTelemetry:
    """Render one page from a worker-local fitz.Document and compute telemetry + thumbnail."""
    page = doc.load_page(page_index)
    rect = page.rect
    pix = page.get_pixmap(dpi=SCAN_DPI, colorspace=fitz.csRGB, alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
    hist, peak_chroma, peak_sat, total_pixels = compute_chroma_sat_histogram(arr)

    thumb_png = b""
    if render_thumb:
        if pix.width > THUMB_MAX_WIDTH:
            scale = THUMB_MAX_WIDTH / max(rect.width, 1.0)
            thumb_pix = page.get_pixmap(
                matrix=fitz.Matrix(scale, scale),
                colorspace=fitz.csRGB,
                alpha=False,
            )
            thumb_png = thumb_pix.tobytes("png")
        else:
            thumb_png = pix.tobytes("png")

    return PageTelemetry(
        page_index=page_index,
        width_pt=float(rect.width),
        height_pt=float(rect.height),
        total_pixels=total_pixels,
        peak_chroma=peak_chroma,
        peak_saturation=peak_sat,
        histogram=hist,
        thumbnail_png=thumb_png,
    )


# Process-local document handle for ProcessPoolExecutor workers (100% MuPDF thread-safe).
_WORKER_DOC: fitz.Document | None = None


def _init_worker(pdf_path_str: str, password: str | None) -> None:
    global _WORKER_DOC
    doc = fitz.open(pdf_path_str)
    if doc.needs_pass and (not password or not doc.authenticate(password)):
        doc.close()
        raise PasswordRequiredError("Invalid password for encrypted PDF.")
    _WORKER_DOC = doc


def _worker_process_chunk(args: tuple[list[int], bool]) -> list[PageTelemetry]:
    page_indices, render_thumb = args
    if _WORKER_DOC is None:
        raise RuntimeError("Worker document was not initialized.")
    return [_analyze_page_from_doc(_WORKER_DOC, idx, render_thumb) for idx in page_indices]


def open_and_validate_pdf(pdf_path: str | Path, password: str | None = None) -> tuple[fitz.Document, int]:
    """Open a PDF, authenticate if encrypted, and validate page count."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {path}")
    doc = fitz.open(str(path))
    if doc.needs_pass and (not password or not doc.authenticate(password)):
        doc.close()
        raise PasswordRequiredError("This PDF is password-protected.")
    total_pages = len(doc)
    if total_pages <= 0:
        doc.close()
        raise ValueError("This PDF contains 0 pages.")
    return doc, total_pages


def analyze_pdf(
    pdf_path: str | Path,
    *,
    password: str | None = None,
    render_thumbnails: bool = True,
    max_workers: int | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> AnalysisResult:
    """Scan all pages of a PDF safely across CPU cores and return cached PageTelemetry."""
    start = time.perf_counter()
    path = Path(pdf_path).resolve()

    doc, total_pages = open_and_validate_pdf(path, password=password)
    pages_out: list[PageTelemetry | None] = [None] * total_pages

    # For small PDFs or single-worker requests, avoid process-spawn latency.
    cpu_count = os.cpu_count() or 2
    effective_workers = max_workers if max_workers is not None else min(cpu_count, 8)
    use_multiprocess = total_pages >= 12 and effective_workers > 1

    try:
        if not use_multiprocess:
            for idx in range(total_pages):
                if cancel_event is not None and cancel_event.is_set():
                    raise AnalysisCancelledError("PDF scan cancelled by user.")
                pages_out[idx] = _analyze_page_from_doc(doc, idx, render_thumbnails)
                if on_progress is not None:
                    on_progress(idx + 1, total_pages)
        else:
            doc.close()
            doc = None
            chunk_size = max(2, min(8, total_pages // (effective_workers * 2) or 1))
            chunks = [
                list(range(i, min(i + chunk_size, total_pages)))
                for i in range(0, total_pages, chunk_size)
            ]
            completed = 0
            with ProcessPoolExecutor(
                max_workers=effective_workers,
                initializer=_init_worker,
                initargs=(str(path), password),
            ) as pool:
                futures = [
                    pool.submit(_worker_process_chunk, (chunk, render_thumbnails))
                    for chunk in chunks
                ]
                for future in as_completed(futures):
                    if cancel_event is not None and cancel_event.is_set():
                        for f in futures:
                            f.cancel()
                        raise AnalysisCancelledError("PDF scan cancelled by user.")
                    chunk_results = future.result()
                    for item in chunk_results:
                        pages_out[item.page_index] = item
                    completed += len(chunk_results)
                    if on_progress is not None:
                        on_progress(completed, total_pages)
    finally:
        if doc is not None:
            doc.close()

    elapsed = time.perf_counter() - start
    finalized = [p for p in pages_out if p is not None]
    return AnalysisResult(
        pdf_path=path,
        total_pages=total_pages,
        elapsed_sec=elapsed,
        pages=finalized,
        password=password,
    )


def render_page_preview(
    pdf_path: str | Path,
    page_index: int,
    settings: DetectionSettings,
    *,
    max_dimension: int = 920,
    highlight_color_pixels: bool = False,
    password: str | None = None,
) -> tuple[bytes, int, int, float]:
    """Render a crisp high-res RGB PNG for the Page Inspector, optionally overlaying color pixels.

    Returns (png_bytes, width, height, exact_color_fraction_at_preview_res).
    """
    with _FITZ_LOCK:
        doc, total_pages = open_and_validate_pdf(pdf_path, password=password)
        try:
            if page_index < 0 or page_index >= total_pages:
                raise IndexError(f"Page index {page_index} out of range (0..{total_pages - 1}).")
            page = doc.load_page(page_index)
            rect = page.rect
            longest = max(rect.width, rect.height, 1.0)
            scale = min(2.5, max(0.5, max_dimension / longest))
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3)).copy()
            w, h = pix.width, pix.height
            plain_png = b"" if highlight_color_pixels else pix.tobytes("png")
        finally:
            doc.close()

    max_c = np.max(arr, axis=2)
    min_c = np.min(arr, axis=2)
    chroma = max_c.astype(np.int32) - min_c.astype(np.int32)
    safe_max = np.where(max_c > 0, max_c.astype(np.float32), 1.0)
    sat = chroma.astype(np.float32) / safe_max
    c_floor = (settings.min_chroma // 4) * 4
    s_floor = int(round(settings.saturation_threshold * SAT_BINS)) / SAT_BINS
    color_mask = (chroma >= c_floor) & (sat >= s_floor)
    color_frac = float(np.mean(color_mask))

    if highlight_color_pixels:
        luma = (
            0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        ).astype(np.float32)
        muted = np.clip(luma * 0.78 + 48.0, 0, 255).astype(np.uint8)
        out = np.stack([muted, muted, muted], axis=2)
        out[color_mask, 0] = np.clip(arr[color_mask, 0] * 0.25 + 225 * 0.75, 0, 255).astype(np.uint8)
        out[color_mask, 1] = np.clip(arr[color_mask, 1] * 0.25 + 29 * 0.75, 0, 255).astype(np.uint8)
        out[color_mask, 2] = np.clip(arr[color_mask, 2] * 0.25 + 72 * 0.75, 0, 255).astype(np.uint8)
        with _FITZ_LOCK:
            out_pix = fitz.Pixmap(fitz.csRGB, w, h, out.tobytes(), False)
            return out_pix.tobytes("png"), w, h, color_frac

    return plain_png, w, h, color_frac


def _insert_grayscale_page(target_doc: fitz.Document, src_page: fitz.Page) -> None:
    """Render a source page to crisp DeviceGray and insert it preserving original page dimensions."""
    rect = src_page.rect
    pix = src_page.get_pixmap(dpi=GRAYSCALE_EXPORT_DPI, colorspace=fitz.csGRAY, alpha=False)
    new_page = target_doc.new_page(width=rect.width, height=rect.height)
    new_page.insert_image(rect, pixmap=pix)


def export_split_pdfs(
    input_pdf_path: str | Path,
    summary: ClassificationSummary,
    *,
    color_output_path: str | Path | None = None,
    bw_output_path: str | Path | None = None,
    convert_bw_to_grayscale: bool = False,
    page_telemetries: list[PageTelemetry] | None = None,
    password: str | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> ExportResult:
    """Write selected Color and/or B&W PDFs safely with optimization and overwrite guards."""
    src_path = Path(input_pdf_path).resolve()
    result = ExportResult()

    c_out = Path(color_output_path).resolve() if color_output_path else None
    b_out = Path(bw_output_path).resolve() if bw_output_path else None

    if c_out is not None and c_out == src_path:
        raise ValueError("Color output path cannot overwrite the currently open source PDF.")
    if b_out is not None and b_out == src_path:
        raise ValueError("B&W output path cannot overwrite the currently open source PDF.")
    if c_out is not None and b_out is not None and c_out == b_out:
        raise ValueError("Color and B&W output paths must be different files.")

    with _FITZ_LOCK:
        doc, _ = open_and_validate_pdf(src_path, password=password)
        total_steps = (len(summary.color_pages) if c_out else 0) + (len(summary.bw_pages) if b_out else 0)
        done_steps = 0

        try:
            # Export Color PDF
            if c_out is not None:
                if not summary.color_pages:
                    result.skipped_messages.append("No color pages to export; Color PDF was not created.")
                else:
                    c_out.parent.mkdir(parents=True, exist_ok=True)
                    color_doc = fitz.open()
                    try:
                        for start_p, end_p in contiguous_ranges(summary.color_pages):
                            if cancel_event is not None and cancel_event.is_set():
                                raise AnalysisCancelledError("Export cancelled by user.")
                            color_doc.insert_pdf(doc, from_page=start_p, to_page=end_p)
                            done_steps += end_p - start_p + 1
                            if on_progress is not None:
                                on_progress(done_steps, max(total_steps, 1), "Exporting Color PDF...")
                        color_doc.save(str(c_out), garbage=3, deflate=True)
                        result.color_path = c_out
                        result.color_page_count = len(summary.color_pages)
                    finally:
                        color_doc.close()

            # Export Grayscale / B&W PDF
            if b_out is not None:
                if not summary.bw_pages:
                    result.skipped_messages.append("No B&W pages to export; Grayscale PDF was not created.")
                else:
                    b_out.parent.mkdir(parents=True, exist_ok=True)
                    bw_doc = fitz.open()
                    chroma_by_page = (
                        {t.page_index: t.peak_chroma for t in page_telemetries}
                        if page_telemetries
                        else {}
                    )
                    try:
                        if not convert_bw_to_grayscale:
                            for start_p, end_p in contiguous_ranges(summary.bw_pages):
                                if cancel_event is not None and cancel_event.is_set():
                                    raise AnalysisCancelledError("Export cancelled by user.")
                                bw_doc.insert_pdf(doc, from_page=start_p, to_page=end_p)
                                done_steps += end_p - start_p + 1
                                if on_progress is not None:
                                    on_progress(done_steps, max(total_steps, 1), "Exporting B&W PDF...")
                        else:
                            for p_idx in summary.bw_pages:
                                if cancel_event is not None and cancel_event.is_set():
                                    raise AnalysisCancelledError("Export cancelled by user.")
                                has_any_chroma = chroma_by_page.get(p_idx, 255) >= 4
                                if has_any_chroma:
                                    _insert_grayscale_page(bw_doc, doc.load_page(p_idx))
                                    result.grayscale_converted_pages += 1
                                else:
                                    bw_doc.insert_pdf(doc, from_page=p_idx, to_page=p_idx)
                                done_steps += 1
                                if on_progress is not None:
                                    on_progress(done_steps, max(total_steps, 1), "Converting & Exporting B&W PDF...")

                        bw_doc.save(str(b_out), garbage=3, deflate=True)
                        result.bw_path = b_out
                        result.bw_page_count = len(summary.bw_pages)
                    finally:
                        bw_doc.close()
        finally:
            doc.close()

    return result
