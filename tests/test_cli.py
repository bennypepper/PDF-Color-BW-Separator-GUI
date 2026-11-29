"""Unit tests for the argparse CLI interface."""

from __future__ import annotations

import json
from pathlib import Path

from tests.test_engine import _create_synthetic_pdf

from pdf_separator.cli import main as cli_main


def test_cli_json_ranges_only(tmp_path: Path, capsys) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "cli_sample.pdf")
    code = cli_main([str(pdf_path), "--ranges-only", "--json", "--single-sided", "--workers", "1"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_pages"] == 6
    assert payload["color_pages_1indexed"] == [2]
    assert payload["bw_pages_1indexed"] == [1, 3, 4, 5, 6]
    assert payload["color_ranges"] == "2"
    assert payload["bw_ranges"] == "1, 3-6"
    assert payload["color_output"] is None


def test_cli_export_to_dir(tmp_path: Path) -> None:
    pdf_path = _create_synthetic_pdf(tmp_path / "report.pdf")
    out_dir = tmp_path / "out"
    code = cli_main([str(pdf_path), "-o", str(out_dir), "--preset", "balanced", "--workers", "1"])
    assert code == 0
    assert (out_dir / "report_color.pdf").exists()
    assert (out_dir / "report_bw.pdf").exists()


def test_cli_missing_file_returns_2(tmp_path: Path) -> None:
    code = cli_main([str(tmp_path / "does_not_exist.pdf")])
    assert code == 2


def test_cli_encrypted_pdf_returns_3_without_password(tmp_path: Path) -> None:
    enc = _create_synthetic_pdf(tmp_path / "locked.pdf", password="pw123")
    assert cli_main([str(enc), "--ranges-only", "--workers", "1"]) == 3
    assert cli_main([str(enc), "--ranges-only", "--password", "pw123", "--workers", "1"]) == 0
