"""PDF text extraction with OCR fallback for scanned pages.

Primary extraction uses pypdf. When a page yields fewer than
MIN_CHARS_BEFORE_OCR characters (typical for scanned documents), the page
is rasterized with pypdfium2 and passed to Tesseract (Turkish language
pack). OCR dependencies are optional: if they are missing the page is
kept as-is and a warning is logged, so the app still works without a
local Tesseract install.
"""

import logging

from pypdf import PdfReader

logger = logging.getLogger(__name__)

MIN_CHARS_BEFORE_OCR = 50
_OCR_RENDER_SCALE = 2.0  # ~144 dpi, enough for Tesseract


def _ocr_page(pdf_path: str, page_index: int) -> str:
    """Rasterize a single page and OCR it. Returns '' on any failure."""
    try:
        import pypdfium2 as pdfium
        import pytesseract
    except ImportError:
        logger.warning("OCR dependencies not installed; skipping OCR for %s", pdf_path)
        return ""

    try:
        pdf = pdfium.PdfDocument(pdf_path)
        try:
            bitmap = pdf[page_index].render(scale=_OCR_RENDER_SCALE)
            image = bitmap.to_pil()
        finally:
            pdf.close()
        return pytesseract.image_to_string(image, lang="tur")
    except Exception:  # noqa: BLE001 — OCR is best-effort by design
        logger.warning("OCR failed for %s page %d", pdf_path, page_index + 1, exc_info=True)
        return ""


def extract_pages(pdf_path: str) -> list[tuple[int, str]]:
    """Extract text per page: returns [(page_number starting at 1, text)]."""
    reader = PdfReader(pdf_path)
    pages: list[tuple[int, str]] = []
    for index, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if len(text) < MIN_CHARS_BEFORE_OCR:
            ocr_text = _ocr_page(pdf_path, index).strip()
            if len(ocr_text) > len(text):
                text = ocr_text
        pages.append((index + 1, text))
    return pages
