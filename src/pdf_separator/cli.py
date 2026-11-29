"""Command-line interface for PDF Color & B&W Separator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pdf_separator import __version__
from pdf_separator.engine import (
    PasswordRequiredError,
    analyze_pdf,
    classify_pages,
    export_split_pdfs,
)
from pdf_separator.presets import PRESET_ALIASES, PRESET_BY_KEY, DetectionSettings, resolve_preset


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pdf-separator-cli",
        description="Detect and separate color vs. black-and-white pages in a PDF document.",
    )
    parser.add_argument("input", nargs="?", help="Path to input PDF file (defaults to example.pdf if present)")
    parser.add_argument("-o", "--out-dir", type=Path, default=None, help="Output directory (defaults to input folder)")
    parser.add_argument(
        "--preset",
        choices=[*PRESET_BY_KEY.keys(), *PRESET_ALIASES.keys()],
        default="balanced",
        help="Detection preset: low, balanced, or high (default: balanced)",
    )
    parser.add_argument("--saturation", type=float, default=None, help="Override saturation threshold (0.06..0.80)")
    parser.add_argument("--min-chroma", type=int, default=None, help="Override minimum RGB chroma floor (4..68)")
    parser.add_argument("--fraction", type=float, default=None, help="Override color pixel fraction (0.0001..0.02)")
    parser.add_argument(
        "--single-sided",
        action="store_true",
        help="Disable 2-sided duplex sheet pairing (default: 2-sided enabled)",
    )
    parser.add_argument(
        "--grayscale-bw",
        action="store_true",
        help="Convert tinted/forced B&W pages to true DeviceGray in the B&W PDF",
    )
    parser.add_argument(
        "--ranges-only",
        action="store_true",
        help="Only print color & B&W page ranges without exporting PDF files",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON output")
    parser.add_argument("--password", type=str, default=None, help="Password for encrypted PDFs")
    parser.add_argument("--workers", type=int, default=None, help="Max parallel worker processes")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.input) if args.input else Path("example.pdf")
    if not input_path.exists():
        print(f"Error: Input PDF not found: {input_path}", file=sys.stderr)
        return 2

    base = resolve_preset(args.preset).settings
    settings = DetectionSettings(
        saturation_threshold=args.saturation if args.saturation is not None else base.saturation_threshold,
        min_chroma=args.min_chroma if args.min_chroma is not None else base.min_chroma,
        color_fraction_threshold=args.fraction if args.fraction is not None else base.color_fraction_threshold,
    )

    try:
        analysis = analyze_pdf(
            input_path,
            password=args.password,
            render_thumbnails=False,
            max_workers=args.workers,
        )
    except PasswordRequiredError as exc:
        print(f"Error: {exc} Use --password to unlock.", file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"Error analyzing PDF: {exc}", file=sys.stderr)
        return 1

    summary = classify_pages(
        analysis.pages,
        settings,
        is_double_sided=not args.single_sided,
    )

    export_res = None
    if not args.ranges_only:
        out_dir = (args.out_dir or input_path.parent).resolve()
        stem = input_path.stem
        color_out = out_dir / f"{stem}_color.pdf"
        bw_out = out_dir / f"{stem}_bw.pdf"
        export_res = export_split_pdfs(
            input_path,
            summary,
            color_output_path=color_out,
            bw_output_path=bw_out,
            convert_bw_to_grayscale=args.grayscale_bw,
            page_telemetries=analysis.pages,
            password=args.password,
        )

    if args.as_json:
        payload = {
            "input": str(analysis.pdf_path),
            "total_pages": summary.total_pages,
            "elapsed_sec": round(analysis.elapsed_sec, 3),
            "is_double_sided": summary.is_double_sided,
            "color_pages_count": len(summary.color_pages),
            "bw_pages_count": len(summary.bw_pages),
            "color_sheets": summary.color_sheets,
            "bw_sheets": summary.bw_sheets,
            "color_ranges": summary.color_ranges_text,
            "bw_ranges": summary.bw_ranges_text,
            "color_pages_1indexed": [p + 1 for p in summary.color_pages],
            "bw_pages_1indexed": [p + 1 for p in summary.bw_pages],
            "color_output": str(export_res.color_path) if export_res and export_res.color_path else None,
            "bw_output": str(export_res.bw_path) if export_res and export_res.bw_path else None,
        }
        print(json.dumps(payload, indent=2))
        return 0

    print(f"Scanned '{input_path.name}' ({summary.total_pages} pages) in {analysis.elapsed_sec:.2f}s")
    print(f"  Color ({len(summary.color_pages)} pages, {summary.color_sheets} sheets): {summary.color_ranges_text}")
    print(f"  B&W   ({len(summary.bw_pages)} pages, {summary.bw_sheets} sheets): {summary.bw_ranges_text}")
    if export_res is not None:
        if export_res.color_path:
            print(f"  Saved Color PDF: {export_res.color_path}")
        if export_res.bw_path:
            print(f"  Saved B&W PDF:   {export_res.bw_path}")
        for note in export_res.skipped_messages:
            print(f"  Note: {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
