"""PDF handling: text-layer extraction and page-to-image conversion.

Text-based PDFs: extract the text layer first.
Scanned PDFs and images: convert pages to images for vision-capable models.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import pypdf
from PIL import Image


@dataclass
class PDFPage:
    """A single PDF page with extracted text and optional image."""

    page_number: int  # 1-based
    text: str
    image: Image.Image | None = None  # rendered page image, if needed


def extract_text_layer(content: bytes) -> list[PDFPage]:
    """Extract the text layer from every page of a PDF.

    Returns one PDFPage per page.  text may be empty for scanned pages.
    """
    reader = pypdf.PdfReader(io.BytesIO(content))
    pages: list[PDFPage] = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        pages.append(PDFPage(page_number=i, text=text))
    return pages


def render_page_to_image(content: bytes, page_number: int, dpi: int = 150) -> Image.Image:
    """Render a specific PDF page to a PIL Image for vision models.

    page_number is 1-based.
    """
    reader = pypdf.PdfReader(io.BytesIO(content))
    if page_number < 1 or page_number > len(reader.pages):
        raise ValueError(f"page {page_number} out of range (1-{len(reader.pages)})")

    page = reader.pages[page_number - 1]

    # pypdf doesn't render; use a simple approach: convert via pypdf's
    # internal rendering isn't available.  Instead, we return a placeholder
    # and let the caller use pdf2image/pymupdf if installed.  For now,
    # render a blank image with the page text overlaid is not possible
    # without a renderer.  We raise a clear error telling the operator to
    # install pdf2image or pymupdf for scanned PDF support.
    raise RuntimeError(
        "PDF page rendering requires pdf2image or pymupdf. "
        "Install one of them to support scanned PDFs."
    )


def has_scanned_pages(pages: list[PDFPage], threshold_chars: int = 50) -> list[int]:
    """Return page numbers (1-based) that appear to be scanned (little/no text)."""
    scanned: list[int] = []
    for page in pages:
        char_count = len((page.text or "").strip())
        if char_count < threshold_chars:
            scanned.append(page.page_number)
    return scanned


def extract_text_from_image_file(content: bytes) -> str:
    """Placeholder: OCR not available without pytesseract + tesseract binary.

    Returns empty string and lets the vision model handle images.
    """
    return ""
