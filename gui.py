import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pymupdf as fitz
import numpy as np
from PIL import Image, ImageDraw

from main import is_color_image_array

# Configure CustomTkinter appearance
ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")


def create_folder_icon(size=(26, 26)):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    w, h = size
    draw.rounded_rectangle([2, 6, w - 2, h - 3], radius=4, fill="#1a73e8", outline="#1557b0", width=1)
    draw.polygon([(4, 6), (10, 6), (14, 10), (4, 10)], fill="#1557b0")
    return ctk.CTkImage(light_image=img, dark_image=img, size=size)


def create_stack_icon(is_color=True, size=(26, 26)):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    colors = ["#e74c3c", "#2ecc71", "#3498db"] if is_color else ["#7f8c8d", "#95a5a6", "#bdc3c7"]

    offsets = [(2, 2), (5, 5), (8, 8)]
    for i, (ox, oy) in enumerate(offsets):
        draw.rectangle([ox, oy, ox + 16, oy + 18], fill=colors[i], outline="#2c3e50", width=1)
        draw.polygon([(ox + 11, oy), (ox + 16, oy + 5), (ox + 11, oy + 5)], fill="#ffffff", outline="#2c3e50")

    return ctk.CTkImage(light_image=img, dark_image=img, size=size)


class PDFSeparatorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("PDF Color & Black-and-White Separator")
        self.geometry("820x680")
        self.minsize(580, 520)
        self.configure(fg_color="#f4f6f9")

        # State Variables
        self.current_pdf_path = None
        self.total_pages = 0
        self.raw_color_pages = []  # 0-indexed
        self.final_color_pages = []  # 0-indexed
        self.final_bw_pages = []  # 0-indexed
        self.is_analyzing = False
        self.analysis_time_sec = 0.0

        self.saturation_thresh = 0.35
        self.fraction_thresh = 0.001

        # Icons
        self.folder_icon = create_folder_icon((26, 26))
        self.color_stack_icon = create_stack_icon(is_color=True, size=(26, 26))
        self.bw_stack_icon = create_stack_icon(is_color=False, size=(26, 26))

        self.build_ui()

    def build_ui(self):
        # Grid layout expansion
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        # 1. Top Header Area (Full Width Open PDF Button)
        self.header_frame = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=12, border_width=1, border_color="#e0e0e0")
        self.header_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=(12, 6))

        self.btn_open = ctk.CTkButton(
            self.header_frame,
            text="  Open PDF File",
            image=self.folder_icon,
            compound="left",
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#eef3fd",
            text_color="#1a73e8",
            hover_color="#dbe6fe",
            height=48,
            corner_radius=10,
            command=self.browse_pdf
        )
        self.btn_open.pack(fill="x", padx=12, pady=(12, 8))

        # 2. Options Frame (Switch + Advanced sensitivity toggle + About button)
        self.options_frame = ctk.CTkFrame(self.header_frame, fg_color="#f8f9fa", corner_radius=8)
        self.options_frame.pack(fill="x", padx=12, pady=(0, 12))

        self.double_sided_var = tk.BooleanVar(value=True)
        self.switch_double_sided = ctk.CTkSwitch(
            self.options_frame,
            text="2-Sided Printing Mode (Keeps paired back-pages with color front)",
            variable=self.double_sided_var,
            onvalue=True,
            offvalue=False,
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.update_page_lists
        )
        self.switch_double_sided.pack(side="left", padx=12, pady=8)

        # About Button
        self.btn_about = ctk.CTkButton(
            self.options_frame,
            text="About",
            width=65,
            height=28,
            fg_color="#e9ecef",
            text_color="#495057",
            hover_color="#dee2e6",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.show_about_dialog
        )
        self.btn_about.pack(side="right", padx=(4, 12), pady=8)

        # Advanced Sensitivity Toggle Button
        self.btn_toggle_adv = ctk.CTkButton(
            self.options_frame,
            text="Advanced Sensitivity",
            width=130,
            height=28,
            fg_color="#e9ecef",
            text_color="#495057",
            hover_color="#dee2e6",
            font=ctk.CTkFont(size=11),
            command=self.toggle_advanced_settings
        )
        self.btn_toggle_adv.pack(side="right", padx=4, pady=8)

        # Advanced Settings Panel (Hidden by default)
        self.adv_frame = ctk.CTkFrame(self.header_frame, fg_color="#ffffff", corner_radius=8)

        lbl_sat = ctk.CTkLabel(self.adv_frame, text="Saturation Threshold (Default 0.35):", font=ctk.CTkFont(size=11))
        lbl_sat.grid(row=0, column=0, sticky="w", padx=12, pady=4)
        self.slider_sat = ctk.CTkSlider(self.adv_frame, from_=0.05, to=0.90, number_of_steps=85, command=self.on_slider_change)
        self.slider_sat.set(0.35)
        self.slider_sat.grid(row=0, column=1, padx=8, pady=4, sticky="ew")
        self.lbl_sat_val = ctk.CTkLabel(self.adv_frame, text="0.35", font=ctk.CTkFont(size=11, weight="bold"))
        self.lbl_sat_val.grid(row=0, column=2, padx=8, pady=4)

        lbl_frac = ctk.CTkLabel(self.adv_frame, text="Color Pixel Fraction (Default 0.0010):", font=ctk.CTkFont(size=11))
        lbl_frac.grid(row=1, column=0, sticky="w", padx=12, pady=4)
        self.slider_frac = ctk.CTkSlider(self.adv_frame, from_=0.0001, to=0.0200, number_of_steps=199, command=self.on_slider_change)
        self.slider_frac.set(0.0010)
        self.slider_frac.grid(row=1, column=1, padx=8, pady=4, sticky="ew")
        self.lbl_frac_val = ctk.CTkLabel(self.adv_frame, text="0.0010", font=ctk.CTkFont(size=11, weight="bold"))
        self.lbl_frac_val.grid(row=1, column=2, padx=8, pady=4)

        self.adv_frame.columnconfigure(1, weight=1)

        # 3. Main Status & Progress Area
        self.status_card = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=12, border_width=1, border_color="#e0e0e0")
        self.status_card.grid(row=1, column=0, sticky="ew", padx=15, pady=4)

        self.lbl_status = ctk.CTkLabel(
            self.status_card,
            text="Please open a PDF file to analyze",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#495057"
        )
        self.lbl_status.pack(pady=(10, 4))

        self.progress_bar = ctk.CTkProgressBar(self.status_card, height=8, progress_color="#1a73e8")
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=25, pady=6)
        self.progress_bar.pack_forget()

        # Summary Info & Action Buttons Container
        self.summary_action_frame = ctk.CTkFrame(self.status_card, fg_color="transparent")

        self.info_box = ctk.CTkFrame(self.summary_action_frame, fg_color="#f8f9fa", corner_radius=8)
        self.info_box.pack(fill="x", padx=12, pady=(4, 8))

        self.lbl_doc_title = ctk.CTkLabel(self.info_box, text="PDF Document: -", font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
        self.lbl_doc_title.pack(anchor="w", padx=12, pady=(6, 2))

        self.lbl_color_count = ctk.CTkLabel(self.info_box, text="Color pages: -", font=ctk.CTkFont(size=12), text_color="#d93025", anchor="w")
        self.lbl_color_count.pack(anchor="w", padx=12, pady=1)

        self.lbl_bw_count = ctk.CTkLabel(self.info_box, text="Grayscale pages: -", font=ctk.CTkFont(size=12), text_color="#5f6368", anchor="w")
        self.lbl_bw_count.pack(anchor="w", padx=12, pady=(1, 6))

        # RESPONSIVE GRID FOR ACTION BUTTONS
        self.action_grid = ctk.CTkFrame(self.summary_action_frame, fg_color="transparent")
        self.action_grid.pack(fill="x", padx=12, pady=(0, 8))

        self.action_grid.columnconfigure(0, weight=1)
        self.action_grid.columnconfigure(1, weight=1)
        self.action_grid.columnconfigure(2, weight=1)

        self.btn_save_color = ctk.CTkButton(
            self.action_grid,
            text="Save Color Pages PDF",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#e6f4ea",
            text_color="#137333",
            hover_color="#ceead6",
            height=44,
            corner_radius=8,
            command=self.save_color_pdf
        )
        self.btn_save_color.grid(row=0, column=0, padx=4, pady=4, sticky="ew")

        self.btn_save_bw = ctk.CTkButton(
            self.action_grid,
            text="Save Grayscale Pages PDF",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#f1f3f4",
            text_color="#3c4043",
            hover_color="#e8eaed",
            height=44,
            corner_radius=8,
            command=self.save_bw_pdf
        )
        self.btn_save_bw.grid(row=0, column=1, padx=4, pady=4, sticky="ew")

        self.btn_save_both = ctk.CTkButton(
            self.action_grid,
            text="Separate & Save Both",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#1a73e8",
            text_color="#ffffff",
            hover_color="#1557b0",
            height=44,
            corner_radius=8,
            command=self.save_both_pdf
        )
        self.btn_save_both.grid(row=0, column=2, padx=4, pady=4, sticky="ew")

        # 4. Results List Boxes (Color & BW Pages)
        self.results_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.results_frame.grid(row=3, column=0, sticky="nsew", padx=15, pady=(6, 12))

        self.results_frame.columnconfigure(0, weight=1)
        self.results_frame.rowconfigure(0, weight=1)
        self.results_frame.rowconfigure(1, weight=1)

        # Color Pages Result Card
        self.color_card = ctk.CTkFrame(self.results_frame, fg_color="#ffffff", corner_radius=12, border_width=1, border_color="#e0e0e0")
        self.color_card.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        self.color_card.rowconfigure(1, weight=1)
        self.color_card.columnconfigure(0, weight=1)

        color_header_frame = ctk.CTkFrame(self.color_card, fg_color="transparent")
        color_header_frame.grid(row=0, column=0, sticky="ew", padx=12, pady=(6, 2))
        ctk.CTkLabel(color_header_frame, text="Color Pages", font=ctk.CTkFont(size=13, weight="bold"), text_color="#d93025").pack(side="left")
        ctk.CTkLabel(color_header_frame, text="", image=self.color_stack_icon).pack(side="right")

        self.txt_color_pages = ctk.CTkTextbox(
            self.color_card,
            corner_radius=8,
            fg_color="#f8f9fa",
            text_color="#202124",
            font=ctk.CTkFont(size=12, family="Consolas"),
            wrap="word"
        )
        self.txt_color_pages.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

        # Grayscale / B&W Pages Result Card
        self.bw_card = ctk.CTkFrame(self.results_frame, fg_color="#ffffff", corner_radius=12, border_width=1, border_color="#e0e0e0")
        self.bw_card.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.bw_card.rowconfigure(1, weight=1)
        self.bw_card.columnconfigure(0, weight=1)

        bw_header_frame = ctk.CTkFrame(self.bw_card, fg_color="transparent")
        bw_header_frame.grid(row=0, column=0, sticky="ew", padx=12, pady=(6, 2))
        ctk.CTkLabel(bw_header_frame, text="Grayscale / Black & White Pages", font=ctk.CTkFont(size=13, weight="bold"), text_color="#5f6368").pack(side="left")
        ctk.CTkLabel(bw_header_frame, text="", image=self.bw_stack_icon).pack(side="right")

        self.txt_bw_pages = ctk.CTkTextbox(
            self.bw_card,
            corner_radius=8,
            fg_color="#f8f9fa",
            text_color="#202124",
            font=ctk.CTkFont(size=12, family="Consolas"),
            wrap="word"
        )
        self.txt_bw_pages.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

    def show_about_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("About PDF Color & B&W Separator")
        dialog.geometry("520x430")
        dialog.resizable(False, False)
        dialog.focus()
        dialog.grab_set()

        frame = ctk.CTkFrame(dialog, fg_color="#ffffff", corner_radius=12)
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(
            frame,
            text="PDF Color & Black-and-White Separator",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#1a73e8"
        ).pack(pady=(15, 2))

        ctk.CTkLabel(
            frame,
            text="Version 2.0 (GUI & Multi-Core Edition)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#5f6368"
        ).pack(pady=(0, 10))

        about_info = (
            "Developer: Benny Pepper\n\n"
            "About Application:\n"
            "An automated desktop tool designed to scan PDF documents, detect color vs. "
            "black-and-white (grayscale) pages using multi-core RAM processing, and split them "
            "into separate output PDF files.\n\n"
            "Original Inspiration & Credits:\n"
            "This application is based on and inspired by the original repository:\n"
            "https://github.com/RicePasteM/Color-BW-Separator-for-PDF\n\n"
            "Key Features:\n"
            "• Multi-core parallel page scanning (~25+ pages/sec)\n"
            "• 2-Sided printing layout preservation\n"
            "• Real-time sensitivity threshold controls\n"
            "• Standalone single-file executable"
        )

        txt = ctk.CTkTextbox(frame, width=460, height=220, fg_color="#f8f9fa", font=ctk.CTkFont(size=12))
        txt.pack(padx=15, pady=(5, 10))
        txt.insert("1.0", about_info)
        txt.configure(state="disabled")

        btn_close = ctk.CTkButton(frame, text="Close", width=100, command=dialog.destroy)
        btn_close.pack(pady=(4, 12))

    def toggle_advanced_settings(self):
        if self.adv_frame.winfo_viewable():
            self.adv_frame.pack_forget()
        else:
            self.adv_frame.pack(fill="x", padx=12, pady=(0, 12))

    def on_slider_change(self, val):
        self.saturation_thresh = round(self.slider_sat.get(), 2)
        self.fraction_thresh = round(self.slider_frac.get(), 4)
        self.lbl_sat_val.configure(text=f"{self.saturation_thresh:.2f}")
        self.lbl_frac_val.configure(text=f"{self.fraction_thresh:.4f}")

        if self.current_pdf_path and not self.is_analyzing:
            self.start_pdf_analysis()

    def browse_pdf(self):
        file_path = filedialog.askopenfilename(
            title="Select PDF File to Analyze",
            filetypes=[("PDF Documents", "*.pdf"), ("All Files", "*.*")]
        )
        if file_path:
            self.current_pdf_path = file_path
            self.start_pdf_analysis()

    def start_pdf_analysis(self):
        if self.is_analyzing or not self.current_pdf_path:
            return

        self.is_analyzing = True
        self.btn_open.configure(state="disabled")
        self.summary_action_frame.pack_forget()

        self.lbl_status.configure(text="Analyzing PDF pages in parallel...", text_color="#1a73e8")
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=25, pady=6)

        self.txt_color_pages.delete("1.0", "end")
        self.txt_bw_pages.delete("1.0", "end")

        threading.Thread(target=self._analyze_worker, daemon=True).start()

    def _analyze_worker(self):
        start_time = time.time()
        try:
            doc = fitz.open(self.current_pdf_path)
            self.total_pages = len(doc)
            self.raw_color_pages = []

            sat = self.saturation_thresh
            frac = self.fraction_thresh

            def process_page(p_num):
                page = doc.load_page(p_num)
                pix = page.get_pixmap(colorspace=fitz.csRGB)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
                is_col = is_color_image_array(arr, sat, frac)
                return p_num, is_col

            completed_count = 0
            with ThreadPoolExecutor() as executor:
                futures = {executor.submit(process_page, p): p for p in range(self.total_pages)}
                for future in as_completed(futures):
                    p_num, is_col = future.result()
                    if is_col:
                        self.raw_color_pages.append(p_num)
                    completed_count += 1
                    prog = completed_count / self.total_pages
                    self.after(0, self._update_progress, prog, completed_count, self.total_pages)

            self.raw_color_pages.sort()
            doc.close()
            self.analysis_time_sec = time.time() - start_time
            self.after(0, self._finish_analysis)
        except Exception as e:
            self.after(0, self._handle_error, str(e))

    def _update_progress(self, prog, current, total):
        self.progress_bar.set(prog)
        self.lbl_status.configure(text=f"Analyzing page {current} of {total} (Multi-threaded)...")

    def _handle_error(self, err_msg):
        self.is_analyzing = False
        self.btn_open.configure(state="normal")
        self.progress_bar.pack_forget()
        self.lbl_status.configure(text="Error processing PDF", text_color="#d93025")
        messagebox.showerror("PDF Processing Error", f"Failed to analyze PDF:\n{err_msg}")

    def _finish_analysis(self):
        self.is_analyzing = False
        self.btn_open.configure(state="normal")
        self.progress_bar.pack_forget()

        filename = os.path.basename(self.current_pdf_path)
        self.lbl_status.configure(
            text=f"Analysis Complete ({self.analysis_time_sec:.2f} seconds)",
            text_color="#137333"
        )
        self.lbl_doc_title.configure(text=f'PDF Document: "{filename}"')

        self.update_page_lists()
        self.summary_action_frame.pack(fill="x", expand=True)

    def update_page_lists(self):
        if self.total_pages == 0:
            return

        is_double = self.double_sided_var.get()
        color_pages = list(self.raw_color_pages)

        if is_double:
            for p in list(color_pages):
                if p % 2 == 0 and (p + 1) not in color_pages and (p + 1) < self.total_pages:
                    color_pages.append(p + 1)
                if p % 2 == 1 and (p - 1) not in color_pages and (p - 1) >= 0:
                    color_pages.append(p - 1)

        self.final_color_pages = sorted(list(set(color_pages)))
        self.final_bw_pages = [p for p in range(self.total_pages) if p not in self.final_color_pages]

        color_str = ", ".join(str(p + 1) for p in self.final_color_pages) if self.final_color_pages else "None"
        bw_str = ", ".join(str(p + 1) for p in self.final_bw_pages) if self.final_bw_pages else "None"

        self.txt_color_pages.delete("1.0", "end")
        self.txt_color_pages.insert("1.0", color_str)

        self.txt_bw_pages.delete("1.0", "end")
        self.txt_bw_pages.insert("1.0", bw_str)

        self.lbl_color_count.configure(text=f"Color pages: {len(self.final_color_pages)}")
        self.lbl_bw_count.configure(text=f"Grayscale pages: {len(self.final_bw_pages)}")

    def _split_and_save(self, save_color=True, save_bw=True):
        if not self.current_pdf_path or self.total_pages == 0:
            messagebox.showwarning("No PDF Loaded", "Please load and analyze a PDF file first.")
            return

        base_dir = os.path.dirname(self.current_pdf_path)
        base_name, _ = os.path.splitext(os.path.basename(self.current_pdf_path))

        target_color_path = None
        target_bw_path = None

        if save_color and save_bw:
            target_dir = filedialog.askdirectory(title="Select Folder to Save Output PDFs", initialdir=base_dir)
            if not target_dir:
                return
            target_color_path = os.path.join(target_dir, f"{base_name}_color.pdf")
            target_bw_path = os.path.join(target_dir, f"{base_name}_bw.pdf")
        elif save_color:
            target_color_path = filedialog.asksaveasfilename(
                title="Save Color Pages PDF",
                initialdir=base_dir,
                initialfile=f"{base_name}_color.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Documents", "*.pdf")]
            )
            if not target_color_path:
                return
        elif save_bw:
            target_bw_path = filedialog.asksaveasfilename(
                title="Save Grayscale Pages PDF",
                initialdir=base_dir,
                initialfile=f"{base_name}_bw.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Documents", "*.pdf")]
            )
            if not target_bw_path:
                return

        try:
            doc = fitz.open(self.current_pdf_path)

            if target_color_path and len(self.final_color_pages) > 0:
                color_doc = fitz.open()
                for p in self.final_color_pages:
                    color_doc.insert_pdf(doc, from_page=p, to_page=p)
                color_doc.save(target_color_path)
                color_doc.close()

            if target_bw_path and len(self.final_bw_pages) > 0:
                bw_doc = fitz.open()
                for p in self.final_bw_pages:
                    bw_doc.insert_pdf(doc, from_page=p, to_page=p)
                bw_doc.save(target_bw_path)
                bw_doc.close()

            doc.close()

            msg = "PDF saved successfully!\n"
            if target_color_path:
                msg += f"\n• Color PDF: {target_color_path}"
            if target_bw_path:
                msg += f"\n• Grayscale PDF: {target_bw_path}"

            messagebox.showinfo("Save Complete", msg)
        except Exception as e:
            messagebox.showerror("Save Error", f"An error occurred while saving PDFs:\n{e}")

    def save_color_pdf(self):
        self._split_and_save(save_color=True, save_bw=False)

    def save_bw_pdf(self):
        self._split_and_save(save_color=False, save_bw=True)

    def save_both_pdf(self):
        self._split_and_save(save_color=True, save_bw=True)


if __name__ == '__main__':
    app = PDFSeparatorApp()
    app.mainloop()
