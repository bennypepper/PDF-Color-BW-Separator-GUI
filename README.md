<p align="center">
  <img src="docs/screenshots/workbench.png" alt="PDF Color and B&W Separator page inspector in light mode" width="49%" />
  <img src="docs/screenshots/dark.png" alt="PDF Color and B&W Separator document settings in dark mode" width="49%" />
</p>

# PDF Color & Black-and-White Separator

A high-performance desktop GUI and CLI application for inspecting PDF documents, accurately differentiating color pages from black-and-white (grayscale) pages across CPU cores, and exporting clean split PDFs or print-ready page ranges.

Developed by **Benny Pepper** with a desktop Liquid Glass interface (Light & Dark Mode) powered by **PySide6 (Qt 6)**, **PyMuPDF**, and **NumPy**.

---

## Highlights (v3.0)

- **Floating Liquid Glass Controls & Windows 11 Acrylic Backdrop (Light, Dark & System Auto)**: Native Windows 11 DWM Acrylic see-through window canvas with floating capsule toolbar, bottom summary & zoom capsules, refractive Liquid Glass sliders, and a resizable 2-tab Inspector (`Page` / `Document`) that live-blur scrolling PDF pages underneath, plus a **Glass appearance** (`Clear` to `Tinted`) slider and **Reduce transparency** toggle in `Settings`.
- **Clean Non-Glass Page Grid**: Full-width responsive even-column thumbnail grid with dashed duplex sheet connectors, unmarked quiet B&W pages, spectrum-dot Color badges, link badges for two-sided pairs, and a live thumbnail-size slider.
- **Near-Threshold Review Detection**: Automatically flags B&W pages containing faint or borderline color (`50%` to `100%` of your color area limit) with an amber **Review** pill so you never miss a subtle diagram before printing.
- **Large Page Inspector & Color Pixel Highlight**: Click any page for a full-width preview (double-click or press `Space` for a full-height lightbox), toggle **Highlight color** to inspect exact triggering pixels, and override any page with `Auto` / `Color` / `B&W`.
- **Instant (<5 ms) Color Detection Presets & Advanced Sliders**: Pre-computed 2D `(chroma x saturation)` page histograms let you switch between `Low`, `Balanced`, and `High` presets (or tune `Minimum color area`, `Minimum saturation`, and `Ignore faint color`) without re-rendering the PDF.
- **Unified Export Dialog & Copyable Print Ranges**: Click the bottom summary pill or `Copy` menu to copy compact ranges (`1-30, 37-38`), or open `Export...` (`Ctrl+E`) to export `Both files`, `Color only`, or `B&W only` with optional true DeviceGray grayscale conversion.
- **Thread-Safe Multi-Core Scanning & Encrypted PDF Support**: Uses `ProcessPoolExecutor` with per-worker PyMuPDF document handles, cancellable progress, and password prompt support for protected PDFs.

---

## Quick Start

### Option 1: Standalone Windows Release
Download the pre-built executable and checksum file from the **[GitHub Releases Page](https://github.com/bennypepper/PDF-Color-BW-Separator-GUI/releases)**:
- `PDF_Color_BW_Separator.exe`
- `SHA256SUMS.txt`

### Option 2: Run from Source (Windows, macOS & Linux)
Requires Python `3.10+`.

```bash
git clone https://github.com/bennypepper/PDF-Color-BW-Separator-GUI.git
cd PDF-Color-BW-Separator-GUI
python -m venv .venv
# Activate venv:
#   Windows: .venv\Scripts\activate
#   macOS/Linux: source .venv/bin/activate
pip install -e .
```

Launch the desktop GUI:
```bash
python gui.py
# Or open a PDF directly:
python gui.py path/to/document.pdf
```

Or use the full command-line interface:
```bash
# Print compact ranges as JSON without writing files
python main.py example.pdf --ranges-only --json

# Export split PDFs to an output directory with Strict preset & true grayscale B&W
python main.py document.pdf -o ./output --preset strict --grayscale-bw

# Single-sided mode for password-protected PDF
python main.py locked.pdf --single-sided --password "my-password"
```

---

## Sensitivity Presets & Advanced Parameters

| Preset | Minimum Saturation | Ignore Faint Color (Min Chroma) | Minimum Color Area | Best For |
| :--- | :---: | :---: | :---: | :--- |
| **Low** | `44%` | `36 / 255` | `0.35%` | Finds fewer pages; ignores pastels, warm paper tints, and small corner logos. |
| **Balanced** *(Default)* | `24%` | `20 / 255` | `0.10%` | Good for charts, photos, and colored headings while filtering JPEG noise. |
| **High** | `14%` | `12 / 255` | `0.01%` | Finds more pages, including thin blue hyperlinks, stamps, and subtle highlights. |

Fine-tune all three parameters live inside the **Document** tab -> **Advanced** disclosure. Every adjustment reclassifies the entire document instantaneously.

---

## Keyboard Shortcuts

- `Ctrl+O`: Open PDF
- `Ctrl+E`: Open Export dialog
- `Space` or **Double-Click** on a page/preview: Open full-height large page preview
- `Left` / `Right` / `Up` / `Down`: Navigate pages in the grid
- **Right-Click** on a page thumbnail: Quick `Enlarge`, `Auto`, `Color`, `B&W`, or `Clear All Page Edits`
- **Drag & Drop**: Drop any `.pdf` file anywhere in the window to analyze it

---

## Development & Testing

```bash
pip install -e ".[dev]"
ruff check src tests main.py gui.py
QT_QPA_PLATFORM=offscreen pytest -v
```

### Building a Standalone Executable

```bash
pyinstaller --noconfirm --clean --windowed --onefile \
  --name "PDF_Color_BW_Separator" \
  --icon "assets/app_icon.ico" \
  --add-data "example.pdf:." \
  --paths "src" \
  gui.py
```
*(On Windows PowerShell, use `--add-data "example.pdf;."` with a semicolon.)*

---

## Project Structure

- `src/pdf_separator/engine.py` - Multi-core PyMuPDF analyzer, 2D chroma/saturation histogram engine, duplex pairing, preview heatmap renderer, and PDF exporter
- `src/pdf_separator/presets.py` - Calibrated `High` / `Balanced` / `Strict` presets and discrete slider step ladders
- `src/pdf_separator/cli.py` - Full `argparse` CLI with JSON and range-only modes
- `src/pdf_separator/gui/` - PySide6 Desktop Liquid Glass UI (`main_window.py`, `glass.py`, `win_backdrop.py`, `theme.py`, `controls.py`, `page_grid.py`, `inspector.py`, `dialogs.py`, `workers.py`, `icons.py`)
- `assets/` - Custom multi-resolution application icon (`app_icon.ico`, `app_icon.png`)
- `gui.py` & `main.py` - Top-level GUI and CLI entrypoints (plus backwards-compatible API shims)
- `tests/` - Unit, CLI, and headless Qt GUI integration tests
- `example.pdf` - Public domain sample PDF (*The Tale of Peter Rabbit*)

---

## Attribution & License

Inspired by the original command-line separator by [RicePasteM](https://github.com/RicePasteM/Color-BW-Separator-for-PDF).

Licensed under the [MIT License](LICENSE).
