"""Write one synthetic claim PDF for local upload tests."""

from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

OUT = Path(__file__).with_name("synthetic-claim.pdf")


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(OUT), pagesize=letter)
    pdf.setTitle("Synthetic claim")
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(72, 740, "SYNTHETIC DE-IDENTIFIED MEDICAL CLAIM")
    pdf.setFont("Helvetica", 12)
    lines = [
        "Patient Name: Alex Rivera",
        "Patient DOB: 1990-01-02",
        "NDC or CPT Codes: J1234, 99213",
        "Gross Charges: $1,200.50",
        "Insurance Paid: $800.00",
        "ConnectiveRx Discount: $358.50",
        "Patient Responsibility: $42.00",
    ]
    y = 700
    for line in lines:
        pdf.drawString(72, y, line)
        y -= 28
    pdf.showPage()
    pdf.save()
    print(OUT.resolve())


if __name__ == "__main__":
    main()
