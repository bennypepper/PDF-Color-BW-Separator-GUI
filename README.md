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

To run the application without installing Python dependencies, double-click either of the following files:

1. `PDF_Color_BW_Separator.exe` (Standalone Windows Executable)
2. `Run_App.bat` (Batch Launcher)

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
- `gui.py` - CustomTkinter GUI application source
- `main.py` - Core PDF scanning and splitting library
- `example.pdf` - Public domain sample PDF (The Tale of Peter Rabbit)
- `requirements.txt` - Python dependencies list
- `README.md` - Application documentation
- `LICENSE` - MIT License

---

## License

This project is licensed under the [MIT License](LICENSE).
