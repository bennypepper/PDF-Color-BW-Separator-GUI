"""Top-level desktop GUI launcher for PDF Color & B&W Separator."""

from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path

_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from pdf_separator.gui.main_window import run_app  # noqa: E402

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(run_app())
