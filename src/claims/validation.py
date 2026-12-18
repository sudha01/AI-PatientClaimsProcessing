"""Business checks on an extracted claim."""

from __future__ import annotations

from decimal import Decimal

from claims.schemas import STATUS_NEEDS_REVIEW, STATUS_SUCCEEDED, ExtractedClaim, Finding

CONFIDENCE_THRESHOLD = 0.7
TOLERANCE = Decimal("0.01")
HIGH_VALUE = Decimal("10000")


def validate_claim(claim: ExtractedClaim, rules: list[dict] | None = None) -> list[Finding]:
    """Return findings; any 'error' means the claim needs human review."""
    findings: list[Finding] = []

    def error(code: str, message: str) -> None:
        findings.append(Finding(severity="error", code=code, message=message))

    if claim.confidence < CONFIDENCE_THRESHOLD:
        error("LOW_CONFIDENCE", f"Extraction confidence {claim.confidence:.2f} is below {CONFIDENCE_THRESHOLD}.")

    required = {
        "patient_name": claim.patient_name,
        "patient_dob": claim.patient_dob,
        "gross_charges": claim.gross_charges,
        "insurance_paid": claim.insurance_paid,
        "discount": claim.discount,
        "patient_responsibility": claim.patient_responsibility,
    }
    missing = [name for name, value in required.items() if value is None or value == ""]
    if missing:
        error("MISSING_FIELDS", "Required fields missing: " + ", ".join(missing) + ".")
    if not claim.codes:
        error("MISSING_CODES", "No NDC or CPT codes found on the claim.")

    gross, paid, discount, owed = (
        claim.gross_charges, claim.insurance_paid, claim.discount, claim.patient_responsibility,
    )
    if None not in (gross, paid, discount, owed):
        expected = gross - paid - discount
        if abs(expected - owed) > TOLERANCE:
            error(
                "AMOUNT_MISMATCH",
                f"Patient responsibility {owed} does not equal gross {gross} - insurance paid {paid} "
                f"- discount {discount} = {expected}.",
            )
        if paid > gross:
            error("INSURANCE_EXCEEDS_GROSS", f"Insurance paid {paid} exceeds gross charges {gross}.")
        if owed < 0:
            error("NEGATIVE_RESPONSIBILITY", f"Patient responsibility {owed} is negative.")
        if gross > HIGH_VALUE:
            findings.append(Finding(
                severity="warning", code="HIGH_VALUE",
                message=f"Gross charges {gross} exceed {HIGH_VALUE}; second reviewer required by policy.",
            ))

    for rule in rules or []:
        findings.append(Finding(severity="info", code="POLICY_REF", message=f"Policy retrieved: {rule['text']}"))
    return findings


def status_for(findings: list[Finding]) -> str:
    return STATUS_NEEDS_REVIEW if any(f.severity == "error" for f in findings) else STATUS_SUCCEEDED
