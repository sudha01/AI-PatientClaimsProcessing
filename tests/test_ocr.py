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


def _mixed_pdf() -> bytes:
    """Page 1: text layer (sample). Page 2: image-only scan of the same sample."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(SAMPLE))
    document.import_pages(pdfium.PdfDocument(_scanned_copy()))
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_per_page_ocr_only_for_scanned_pages(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(ocr, "ocr_page", lambda doc, i: calls.append(i) or "scanned page text")
    pages = ocr.read_pdf_pages(_mixed_pdf())
    assert [p["source"] for p in pages] == ["pdf-text", "ocr"]
    assert calls == [1]
    assert ocr.read_pdf_text(_mixed_pdf())[1] == "mixed"


def test_chunking_and_merge() -> None:
    from claims.graph import chunk_pages, merge_claims
    from claims.schemas import ExtractedClaim

    pages = [{"page": i, "text": "x" * 5000, "source": "ocr"} for i in (1, 2, 3)]
    assert len(chunk_pages(pages)) == 3
    first = ExtractedClaim(patient_name="A", codes=["J1"], confidence=0.9)
    last = ExtractedClaim(codes=["J1", "99213"], gross_charges="10", insurance_paid="5",
                          discount="3", patient_responsibility="2", confidence=0.8)
    empty = ExtractedClaim(confidence=0.1)
    merged = merge_claims([first, empty, last])
    assert merged.patient_name == "A" and merged.codes == ["J1", "99213"]
    assert str(merged.gross_charges) == "10" and merged.confidence == 0.8
