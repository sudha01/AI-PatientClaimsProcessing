from io import BytesIO
from pathlib import Path

import pytest

from claims import ocr

SAMPLE = Path(__file__).parent.parent / "samples" / "synthetic-claim.pdf"


def _scanned_copy() -> bytes:
    """Image-only PDF (no text layer) made from the synthetic sample."""
    import pypdfium2 as pdfium

    image = pdfium.PdfDocument(str(SAMPLE))[0].render(scale=2).to_pil().convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="PDF")
    return buffer.getvalue()


def test_text_pdf_skips_ocr(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "ocr_pdf", lambda pdf: pytest.fail("OCR should not run"))
    text, source = ocr.read_pdf_text(SAMPLE.read_bytes())
    assert source == "pdf-text" and "Patient Name" in text


def test_scanned_pdf_falls_back_to_ocr(monkeypatch) -> None:
    monkeypatch.setattr(ocr, "ocr_pdf", lambda pdf: "Patient Name: Alex Rivera")
    text, source = ocr.read_pdf_text(_scanned_copy())
    assert source == "ocr" and "Alex Rivera" in text


def test_real_ocr_reads_scanned_pdf() -> None:
    pytest.importorskip("rapidocr")
    text = ocr.ocr_pdf(_scanned_copy())
    assert "Alex Rivera" in text and "42.00" in text
