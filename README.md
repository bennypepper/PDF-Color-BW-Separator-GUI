# PDF Color & Black-and-White Separator

A desktop application designed to scan PDF documents, differentiate color pages from black-and-white (grayscale) pages using multi-core parallel RAM processing, and split them into separate output PDF files.

Developed by **Benny Pepper**.

---

## Attribution & Credits

This project is based on and inspired by the original command-line separator developed by [RicePasteM](https://github.com/RicePasteM):
- **Original Repository**: [RicePasteM/Color-BW-Separator-for-PDF](https://github.com/RicePasteM/Color-BW-Separator-for-PDF)

This version expands upon the original work by introducing a modern CustomTkinter graphical user interface, an interactive real-time sensitivity controller, 2-sided printing layout preservation, direct memory buffer reading, and multi-core CPU parallel page scanning.

---

## Quick Start (Downloads & Executable)

Download the standalone Windows application directly from the **[GitHub Releases Page](https://github.com/bennypepper/PDF-Color-BW-Separator-GUI/releases/tag/v2.0.0)**.

- **`PDF_Color_BW_Separator.exe`** (Standalone Windows Executable)
- **`Run_App.bat`** (Batch Launcher for Windows)

---

## Sensitivity Threshold Cheatsheet

The application includes an **Advanced Sensitivity Panel** (`Advanced Sensitivity` button in the GUI) to adjust detection behavior depending on your document type:

| Use Case / Goal | Saturation Threshold | Color Pixel Fraction | Description / Expected Behavior |
| :--- | :---: | :---: | :--- |
| **Default (Balanced)** | `0.35` | `0.0010` *(0.1%)* | Standard detection. Accurately catches color diagrams, charts, photos, and colored headers. |
| **Strict Color Only**<br>*(Ignore pastel tones & watermarks)* | `0.45` – `0.50` | `0.0030` – `0.0050` *(0.3% – 0.5%)* | Treats soft lavender/beige backgrounds, pastel highlights, and small corner logos as black-and-white. |
| **High Sensitivity**<br>*(Catch tiny logos, links & beige tones)* | `0.20` – `0.25` | `0.0003` – `0.0005` *(0.03% – 0.05%)* | Detects 1-pixel thin blue hyperlinks, small colored stamps, faint cream/beige tints, and subtle graphics. |
| **Ignore Corner Stamps / Logos Only** | `0.35` | `0.0030` *(0.3%)* | Keeps standard color detection but ignores small header/footer logos that occupy under 0.3% of the page area. |

---

## Cross-Platform Compatibility (macOS & Linux)

While `PDF_Color_BW_Separator.exe` is pre-compiled specifically for Windows, the Python source code (`gui.py`) is **100% cross-platform** and runs natively on **Windows, macOS (Intel & Apple Silicon), and Linux**.

### Running Source on macOS / Linux:
1. Install Python 3.9+ and required dependencies:
   ```bash
   pip3 install -r requirements.txt
   ```
2. Launch the application:
   ```bash
   python3 gui.py
   ```

### Building Native Executables on macOS / Linux:
To compile a native executable bundle (`.app` on macOS or Linux binary) for your specific operating system:
```bash
pip3 install pyinstaller
pyinstaller --noconsole --onefile --name "PDF_Color_BW_Separator" --collect-all customtkinter gui.py
```

---

## Features

- **Full-Width File Selector**: Open and analyze any PDF document.
- **Multi-Core Parallel Scanning**: Scans pages across all CPU cores concurrently at over 25 pages per second.
- **Real-Time Page Summaries**: Displays total page count, color page count, and grayscale page count.
- **Interactive Page Lists**: Displays 1-indexed page numbers for color and grayscale sections.
- **2-Sided Printing Mode**: Preserves double-sided page pair layouts so duplex printing alignment is maintained.
- **Advanced Sensitivity Controls**: Adjust Saturation Threshold and Color Pixel Fraction to customize detection for soft/pastel colors or watermarks.
- **Flexible Export**: Save color pages, grayscale pages, or export both simultaneously.

---

## Running from Source

To run the application directly from Python source code:

1. Install required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Launch the GUI application:
   ```bash
   python gui.py
   ```

3. Or run the command-line interface:
   ```bash
   python main.py
   ```

---

## Project Structure

- `PDF_Color_BW_Separator.exe` - Standalone Windows executable
- `Run_App.bat` - 1-Click Windows batch launcher
- `gui.py` - CustomTkinter GUI application source (Cross-Platform)
- `main.py` - Core PDF scanning and splitting library (Cross-Platform)
- `example.pdf` - Public domain sample PDF (The Tale of Peter Rabbit)
- `requirements.txt` - Python dependencies list
- `README.md` - Application documentation
- `LICENSE` - MIT License

---

## License

This project is licensed under the [MIT License](LICENSE).
