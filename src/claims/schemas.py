"""Pydantic models for extracted claim data and validation findings."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

STATUS_UPLOADED = "UPLOADED"
STATUS_PROCESSING = "PROCESSING"
STATUS_SUCCEEDED = "SUCCEEDED"
STATUS_NEEDS_REVIEW = "NEEDS_REVIEW"
STATUS_FAILED = "FAILED"


class ExtractedClaim(BaseModel):
    """Strict schema the LLM output must satisfy. Unknown keys are rejected."""

    model_config = ConfigDict(extra="forbid")

    patient_name: str | None = None
    patient_dob: str | None = None
    codes: list[str] = Field(default_factory=list)
    gross_charges: Decimal | None = None
    insurance_paid: Decimal | None = None
    discount: Decimal | None = None
    patient_responsibility: Decimal | None = None
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("gross_charges", "insurance_paid", "discount", "patient_responsibility", mode="before")
    @classmethod
    def _parse_money(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.replace("$", "").replace(",", "").strip()
            return cleaned or None
        return value

    @field_validator("codes", mode="before")
    @classmethod
    def _parse_codes(cls, value: object) -> object:
        if value is None:
            return []
        if isinstance(value, str):
            return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
        return value


class Finding(BaseModel):
    severity: Literal["error", "warning", "info"]
    code: str
    message: str
