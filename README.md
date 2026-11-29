# PDF Color & Black-and-White Separator

A high-performance desktop GUI and CLI application for inspecting PDF documents, accurately differentiating color pages from black-and-white (grayscale) pages across CPU cores, and exporting clean split PDFs or print-ready page ranges.

Developed by **Benny Pepper** with a desktop Liquid Glass interface (Light & Dark Mode) powered by **PySide6 (Qt 6)**, **PyMuPDF**, and **NumPy**.

---

## Highlights (v3.0)

- **Desktop Liquid Glass Workbench (Light & Dark Mode)**: Squarish native desktop panels with live backdrop-blurred frost, neutral white specular rims, scroll-edge fades, and WCAG AA+ legibility.
- **Visual Page Thumbnail Grid**: Virtualized thumbnail view of every page with filter tabs (`All`, `Color`, `B&W`, `Paired`, `Manual`), clear status badges, and native drag-and-drop anywhere on the window.
- **Live Page Inspector & Color Pixel Heatmap**: Click any page to inspect it at high resolution and toggle **"Highlight detected color pixels"** to see the exact pixels triggering color detection (e.g., real charts vs. tiny blue hyperlinks).
- **1-Click Per-Page Manual Overrides**: Double-click any page thumbnail, click its badge, press `Space`, or right-click to force a page between Color and B&W.
- **Instant (<5 ms) Sensitivity Presets & Stepped Controls**: Pre-computed 2D `(chroma x saturation)` page histograms let you switch between `High`, `Balanced`, and `Strict` presets or adjust stepped sliders with visible tick lines and step labels without re-rendering the PDF.
- **Noise-Resistant Color Detection**: Combines HSV saturation with a calibrated minimum RGB chroma floor so near-black JPEG compression fringes and warm off-white paper scans are never falsely billed as color.
- **2-Sided (Duplex) Sheet Pairing**: Keeps front and back pages of the same physical sheet together in the Color batch, with clear `PAIRED` badges showing the linked partner page.
- **True Grayscale B&W Export & Copyable Print Ranges**: Copy compact ranges (`1-4, 6-30, 37`) directly into print dialogs, or export optimized split PDFs with optional DeviceGray conversion for tinted/overridden B&W pages.
- **Thread-Safe Multi-Core Scanning & Encrypted PDF Support**: Uses `ProcessPoolExecutor` with per-worker PyMuPDF document handles, live progress with cancellation, and password prompt support for protected PDFs.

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

## Sensitivity Presets & Stepped Parameters

| Preset | Saturation | Min RGB Chroma Floor | Min Color Area | Best For |
| :--- | :---: | :---: | :---: | :--- |
| **High** | `14%` | `12 / 255` | `0.03%` | Catching 1-pixel blue hyperlinks, tiny stamps, and subtle pastel highlights. |
| **Balanced** *(Default)* | `24%` | `20 / 255` | `0.10%` | Standard reports, textbooks, charts, photos, and colored headers while filtering JPEG noise. |
| **Strict** | `44%` | `36 / 255` | `0.35%` | Ignoring soft pastels, cream/warm paper tints, watermarks, and small corner logos. |

Fine-tune all three parameters live using the stepped sliders in the right-hand Inspector panel. Every adjustment reclassifies the entire document instantaneously.

---

## Keyboard Shortcuts

- `Space` or **Double-Click** on a thumbnail: Toggle selected page between Color and B&W
- **Click Badge** (`COLOR` / `B&W` / `PAIRED`): Quick toggle override
- **Right-Click** on a thumbnail: Force Color, Force B&W, Reset to Auto, or Reset All Overrides
- **Drag & Drop**: Drop any `.pdf` file anywhere on the window to analyze it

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
- `src/pdf_separator/gui/` - PySide6 Desktop Liquid Glass UI (`main_window.py`, `glass.py`, `theme.py`, `controls.py`, `page_grid.py`, `inspector.py`, `workers.py`, `icons.py`)
- `assets/` - Custom multi-resolution application icon (`app_icon.ico`, `app_icon.png`)
- `gui.py` & `main.py` - Top-level GUI and CLI entrypoints (plus backwards-compatible API shims)
- `tests/` - Unit, CLI, and headless Qt GUI integration tests
- `example.pdf` - Public domain sample PDF (*The Tale of Peter Rabbit*)

---

## Attribution & License

Inspired by the original command-line separator by [RicePasteM](https://github.com/RicePasteM/Color-BW-Separator-for-PDF).

Licensed under the [MIT License](LICENSE).
