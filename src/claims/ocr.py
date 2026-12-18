"""Local OCR for scanned PDFs (pypdfium2 render + RapidOCR). No external service or binary needed."""

from __future__ import annotations

import os
from io import BytesIO
from typing import Any

from pypdf import PdfReader

MIN_TEXT_CHARS = 20
RENDER_SCALE = 2.0
MAX_PAGES = int(os.environ.get("OCR_MAX_PAGES", "5"))
_engine: Any = None


def ocr_pdf(pdf_bytes: bytes) -> str:
    """Render each page to an image and OCR it. Returns text, one detected line per row."""
    import pypdfium2 as pdfium

    global _engine
    if _engine is None:
        from rapidocr import RapidOCR

        _engine = RapidOCR()
    document = pdfium.PdfDocument(pdf_bytes)
    lines: list[str] = []
    for index in range(min(len(document), MAX_PAGES)):
        image = document[index].render(scale=RENDER_SCALE).to_numpy()
        result = _engine(image)
        lines.extend(result.txts or [])
    return "\n".join(lines)


def read_pdf_text(pdf_bytes: bytes) -> tuple[str, str]:
    """Return (text, source). Uses the PDF text layer, falling back to OCR when it is empty.

    OCR_MODE: auto (default) | always | off.
    """
    mode = os.environ.get("OCR_MODE", "auto").lower()
    if mode != "always":
        reader = PdfReader(BytesIO(pdf_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        if mode == "off" or len(text.strip()) >= MIN_TEXT_CHARS:
            return text, "pdf-text"
    return ocr_pdf(pdf_bytes), "ocr"
