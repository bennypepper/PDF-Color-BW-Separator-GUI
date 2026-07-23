import pymupdf as fitz
import numpy as np
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import os


def is_color_image_array(pixels_uint8, saturation_threshold=0.35, color_fraction_threshold=0.001):
    """
    Direct NumPy buffer color analysis without PIL/PNG overhead.
    """
    arr = pixels_uint8[:, :, :3].astype(np.float32)
    max_c = np.max(arr, axis=2)
    min_c = np.min(arr, axis=2)
    delta = max_c - min_c

    saturation = delta / (max_c + 1e-5)
    color_pixels = saturation > saturation_threshold
    color_fraction = np.mean(color_pixels)

    return color_fraction > color_fraction_threshold


def is_color_page(page, saturation_threshold=0.35, color_fraction_threshold=0.001):
    """
    Fast color page check using direct pixmap memory buffer.
    """
    pix = page.get_pixmap(colorspace=fitz.csRGB)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, 3))
    return is_color_image_array(arr, saturation_threshold, color_fraction_threshold)


def analyze_pdf_color_pages(input_pdf_path, saturation_threshold=0.35, color_fraction_threshold=0.001, max_workers=None):
    """
    Parallel multi-core scan of all pages in a PDF file.
    """
    doc = fitz.open(input_pdf_path)
    total_pages = len(doc)

    def process_page(page_num):
        page = doc.load_page(page_num)
        is_color = is_color_page(page, saturation_threshold, color_fraction_threshold)
        return page_num, is_color

    color_pages = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_page, p): p for p in range(total_pages)}
        for future in tqdm(as_completed(futures), total=total_pages, desc="Scanning PDF"):
            page_num, is_color = future.result()
            if is_color:
                color_pages.append(page_num)

    doc.close()
    return total_pages, sorted(color_pages)


def split_pdf(input_pdf_path, output_color_pdf_path, output_bw_pdf_path, is_double_sided_printing=True, saturation_threshold=0.35, color_fraction_threshold=0.001):
    doc = fitz.open(input_pdf_path)
    total_pages, color_pages = analyze_pdf_color_pages(
        input_pdf_path,
        saturation_threshold=saturation_threshold,
        color_fraction_threshold=color_fraction_threshold
    )

    color_set = set(color_pages)

    # Handle double-sided printing paired pages
    if is_double_sided_printing:
        for page_num in list(color_pages):
            if page_num % 2 == 0 and page_num + 1 not in color_set and page_num + 1 < total_pages:
                color_set.add(page_num + 1)
            if page_num % 2 == 1 and page_num - 1 not in color_set and page_num - 1 >= 0:
                color_set.add(page_num - 1)

    final_color_pages = sorted(list(color_set))
    final_bw_pages = [p for p in range(total_pages) if p not in color_set]

    # Export Color PDF
    if final_color_pages:
        color_doc = fitz.open()
        for p in final_color_pages:
            color_doc.insert_pdf(doc, from_page=p, to_page=p)
        color_doc.save(output_color_pdf_path)
        color_doc.close()

    # Export BW PDF
    if final_bw_pages:
        bw_doc = fitz.open()
        for p in final_bw_pages:
            bw_doc.insert_pdf(doc, from_page=p, to_page=p)
        bw_doc.save(output_bw_pdf_path)
        bw_doc.close()

    doc.close()


if __name__ == '__main__':
    INPUT_PDF_PATH = 'example.pdf'
    OUTPUT_COLOR_PDF_PATH = 'color_pages.pdf'
    OUTPUT_BW_PDF_PATH = 'bw_pages.pdf'
    IS_DOUBLE_SIDED_PRINTING = True

    if os.path.exists(INPUT_PDF_PATH):
        split_pdf(INPUT_PDF_PATH, OUTPUT_COLOR_PDF_PATH, OUTPUT_BW_PDF_PATH, IS_DOUBLE_SIDED_PRINTING)
