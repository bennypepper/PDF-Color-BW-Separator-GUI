"""Thread-safe background task runners using Python threads + queued Qt Signals.

Using Python threading.Thread with a QObject signal emitter avoids PySide6 QThread
C++ lifetime/destruction hazards while keeping every UI callback cleanly queued
on the Qt main event loop.
"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from pdf_separator.engine import (
    AnalysisCancelledError,
    AnalysisResult,
    ClassificationSummary,
    ExportResult,
    PageTelemetry,
    PasswordRequiredError,
    analyze_pdf,
    export_split_pdfs,
    render_page_preview,
)
from pdf_separator.presets import DetectionSettings


class AnalyzeRunner(QObject):
    """Runs multi-core PDF scan off the Qt main thread."""

    progress = Signal(int, int)
    finished = Signal(object)  # AnalysisResult
    passwordRequired = Signal(str)  # pdf_path
    cancelled = Signal()
    failed = Signal(str)
    done = Signal()

    def __init__(
        self,
        pdf_path: Path,
        password: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._pdf_path = pdf_path
        self._password = password
        self._cancel_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._cancel_event.set()

    def wait(self, timeout: float = 2.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        try:
            res: AnalysisResult = analyze_pdf(
                self._pdf_path,
                password=self._password,
                render_thumbnails=True,
                on_progress=lambda cur, tot: self.progress.emit(cur, tot),
                cancel_event=self._cancel_event,
            )
            self.finished.emit(res)
        except PasswordRequiredError:
            self.passwordRequired.emit(str(self._pdf_path))
        except AnalysisCancelledError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.done.emit()


class ExportRunner(QObject):
    """Writes split Color and/or B&W PDFs off the Qt main thread."""

    progress = Signal(int, int, str)
    finished = Signal(object)  # ExportResult
    cancelled = Signal()
    failed = Signal(str)
    done = Signal()

    def __init__(
        self,
        input_pdf_path: Path,
        summary: ClassificationSummary,
        *,
        color_output_path: Path | None,
        bw_output_path: Path | None,
        convert_bw_to_grayscale: bool,
        page_telemetries: list[PageTelemetry],
        password: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._input_pdf_path = input_pdf_path
        self._summary = summary
        self._color_out = color_output_path
        self._bw_out = bw_output_path
        self._grayscale = convert_bw_to_grayscale
        self._telemetries = page_telemetries
        self._password = password
        self._cancel_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._cancel_event.set()

    def wait(self, timeout: float = 2.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        try:
            res: ExportResult = export_split_pdfs(
                self._input_pdf_path,
                self._summary,
                color_output_path=self._color_out,
                bw_output_path=self._bw_out,
                convert_bw_to_grayscale=self._grayscale,
                page_telemetries=self._telemetries,
                password=self._password,
                on_progress=lambda cur, tot, msg: self.progress.emit(cur, tot, msg),
                cancel_event=self._cancel_event,
            )
            self.finished.emit(res)
        except AnalysisCancelledError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.done.emit()


class PreviewRunner(QObject):
    """Renders high-res page preview + optional color-pixel heatmap overlay asynchronously."""

    ready = Signal(int, int, bytes, float)  # request_id, page_index, png_bytes, color_frac
    failed = Signal(int, str)
    done = Signal()

    def __init__(
        self,
        request_id: int,
        pdf_path: Path,
        page_index: int,
        settings: DetectionSettings,
        highlight_color_pixels: bool,
        password: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._request_id = request_id
        self._pdf_path = pdf_path
        self._page_index = page_index
        self._settings = settings
        self._highlight = highlight_color_pixels
        self._password = password
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def wait(self, timeout: float = 2.0) -> None:
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        try:
            png_bytes, _, _, frac = render_page_preview(
                self._pdf_path,
                self._page_index,
                self._settings,
                max_dimension=760,
                highlight_color_pixels=self._highlight,
                password=self._password,
            )
            self.ready.emit(self._request_id, self._page_index, png_bytes, frac)
        except Exception as exc:
            self.failed.emit(self._request_id, str(exc))
        finally:
            self.done.emit()
