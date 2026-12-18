"""Per-page text for claim PDFs: text layer first, local OCR (pypdfium2 + RapidOCR) for pages without text."""

from __future__ import annotations

import os
from io import BytesIO
from typing import Any

from pypdf import PdfReader

MIN_TEXT_CHARS = 20
RENDER_SCALE = 2.0
MAX_PAGES = int(os.environ.get("OCR_MAX_PAGES", "30"))
_engine: Any = None


def _get_engine() -> Any:
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR

        _engine = RapidOCR()
    return _engine


def ocr_page(document: Any, index: int) -> str:
    image = document[index].render(scale=RENDER_SCALE).to_numpy()
    return "\n".join(_get_engine()(image).txts or [])


def ocr_pdf(pdf_bytes: bytes) -> str:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(pdf_bytes)
    return "\n".join(ocr_page(document, i) for i in range(min(len(document), MAX_PAGES)))


def read_pdf_pages(pdf_bytes: bytes) -> list[dict[str, Any]]:
    """Return [{"page", "text", "source"}] per page; source is 'pdf-text' or 'ocr'.

    OCR_MODE: auto (default, OCR only pages with no text layer) | always | off.
    """
    mode = os.environ.get("OCR_MODE", "auto").lower()
    reader = PdfReader(BytesIO(pdf_bytes))
    document = None
    pages: list[dict[str, Any]] = []
    for index, page in enumerate(reader.pages[:MAX_PAGES]):
        text = page.extract_text() or ""
        source = "pdf-text"
        has_image = False
        if mode == "auto":
            try:
                has_image = len(page.images) > 0
            except Exception:
                has_image = False
        needs_ocr = mode == "always" or len(text.strip()) < MIN_TEXT_CHARS or has_image
        if mode != "off" and needs_ocr:
            if document is None:
                import pypdfium2 as pdfium

                document = pdfium.PdfDocument(pdf_bytes)
            ocr_text = ocr_page(document, index)
            # Keep typed text and add text found inside embedded images.
            text = f"{text.strip()}\n{ocr_text}".strip() if len(text.strip()) >= MIN_TEXT_CHARS else ocr_text
            source = "ocr"
        pages.append({"page": index + 1, "text": text, "source": source})
    return pages


def read_pdf_text(pdf_bytes: bytes) -> tuple[str, str]:
    """Return (all text, source) where source is 'pdf-text', 'ocr' or 'mixed'."""
    pages = read_pdf_pages(pdf_bytes)
    sources = {p["source"] for p in pages}
    source = sources.pop() if len(sources) == 1 else "mixed"
    return "\n".join(p["text"] for p in pages), source
