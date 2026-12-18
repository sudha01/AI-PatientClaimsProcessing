"""Generate samples/synthetic-claim-5pages.pdf (synthetic data only).

Pages 1-3 and 5 have a text layer; page 4 is an image-only scan, so OCR is exercised.
"""

from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent.parent / "samples" / "synthetic-claim-5pages.pdf"
OUT_IMAGES = Path(__file__).parent.parent / "samples" / "synthetic-claim-5pages-images.pdf"

PAGES = [
    ("Claim Cover Sheet", ["Patient Name: Jordan Mitchell", "Patient DOB: 1984-07-19",
                           "Provider: Synthetic Family Clinic", "Claim Type: Pharmacy copay assistance"]),
    ("Service Details", ["NDC or CPT Codes: 99214, J3490", "Date of Service: 2026-11-03",
                         "Diagnosis: Synthetic test condition"]),
    ("Pharmacy Notes", ["Prescription filled at Synthetic Pharmacy.", "Quantity: 30. Days supply: 30.",
                        "No real patient data is contained in this document."]),
    ("Insurance Explanation of Benefits (scanned page)",
     ["Insurance Paid: 950.00", "Allowed Amount: 1500.00", "Deductible Applied: 0.00"]),
    ("Claim Summary", ["Gross Charges: 1500.00", "Insurance Paid: 950.00", "ConnectiveRx Discount: 500.00",
                       "Patient Responsibility: 50.00"]),
]


def build_page(title: str, lines: list[str]) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(72, 720, title)
    pdf.setFont("Helvetica", 14)
    for i, line in enumerate(lines):
        pdf.drawString(72, 680 - i * 28, line)
    pdf.save()
    return buffer.getvalue()


def build_image_page(title: str, lines: list[str]) -> bytes:
    """Typed title only; the data lines are pasted in as an embedded image (text inside image)."""
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.utils import ImageReader

    image = Image.new("RGB", (1000, 80 + 70 * len(lines)), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("arial.ttf", 44)
    for i, line in enumerate(lines):
        draw.text((20, 30 + i * 70), line, fill="black", font=font)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(72, 720, title + " (typed title, details in image)")
    pdf.drawImage(ImageReader(image), 72, 660 - image.height * 0.45, width=450, height=image.height * 0.45)
    pdf.save()
    return buffer.getvalue()


def main() -> None:
    merged = pdfium.PdfDocument.new()
    for number, (title, lines) in enumerate(PAGES, start=1):
        page_pdf = build_page(title, lines)
        if number == 4:
            image = pdfium.PdfDocument(page_pdf)[0].render(scale=2).to_pil().convert("RGB")
            buffer = BytesIO()
            image.save(buffer, format="PDF")
            page_pdf = buffer.getvalue()
        merged.import_pages(pdfium.PdfDocument(page_pdf))
    try:
        merged.save(str(OUT))
        print(OUT)
    except PermissionError:
        print(f"Skipped {OUT.name} (file is open elsewhere)")

    embedded = pdfium.PdfDocument.new()
    for title, lines in PAGES:
        embedded.import_pages(pdfium.PdfDocument(build_image_page(title, lines)))
    embedded.save(str(OUT_IMAGES))
    print(OUT_IMAGES)


if __name__ == "__main__":
    main()
