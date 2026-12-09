"""Strict Pydantic schemas for document extraction.

Every extracted field carries:
- value: the extracted value (None if missing/unclear)
- confidence: 0.0-1.0 confidence score
- source_page: 1-based page number where the value was found

If a field is missing or unclear, return null with low confidence — never invent a value.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Reusable field wrapper
# ---------------------------------------------------------------------------


class ExtractedField(BaseModel):
    """A single extracted field with confidence and provenance."""

    value: Any = Field(
        default=None,
        description="Extracted value, or None if missing/unclear.",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Confidence score 0.0-1.0.",
    )
    source_page: int | None = Field(
        default=None,
        ge=1,
        description="1-based page number where the value was found.",
    )

    model_config = {"extra": "forbid"}


# ---------------------------------------------------------------------------
# Invoice line item
# ---------------------------------------------------------------------------


class InvoiceLineItem(BaseModel):
    """One line item on an invoice."""

    description: ExtractedField
    weight: ExtractedField
    weight_unit: ExtractedField = Field(default_factory=lambda: ExtractedField(value="kg"))
    rate: ExtractedField
    amount: ExtractedField
    currency: ExtractedField
    surcharge: ExtractedField = Field(
        default_factory=lambda: ExtractedField(value=None)
    )
    shipment_reference: ExtractedField = Field(
        default_factory=lambda: ExtractedField(value=None)
    )
    line_number: ExtractedField

    @field_validator("amount", mode="before")
    @classmethod
    def _validate_amount(cls, v):
        if v is None:
            return v
        return v

    model_config = {"extra": "forbid"}


# ---------------------------------------------------------------------------
# Surcharge
# ---------------------------------------------------------------------------


class Surcharge(BaseModel):
    """One surcharge on an invoice."""

    code: ExtractedField
    type: ExtractedField  # "flat" or "pct"
    amount: ExtractedField
    approved: ExtractedField = Field(
        default_factory=lambda: ExtractedField(value=None)
    )

    model_config = {"extra": "forbid"}


# ---------------------------------------------------------------------------
# Invoice extraction result
# ---------------------------------------------------------------------------


class InvoiceExtraction(BaseModel):
    """Strict schema for a complete invoice extraction."""

    carrier: ExtractedField
    invoice_number: ExtractedField
    invoice_date: ExtractedField
    currency: ExtractedField
    shipment_id: ExtractedField
    lane_id: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    origin: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    destination: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    pieces: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    line_items: list[InvoiceLineItem]
    surcharges: list[Surcharge]
    fuel_surcharge: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    accessorial_total: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    subtotal: ExtractedField
    tax: ExtractedField = Field(default_factory=lambda: ExtractedField(value=None))
    total: ExtractedField
    confidence_score: ExtractedField

    model_config = {"extra": "forbid"}

    @model_validator(mode="after")
    def _check_arithmetic(self) -> "InvoiceExtraction":
        """Flag arithmetic inconsistency — the engine checks this in code."""
        subtotal_val = self.subtotal.value
        total_val = self.total.value
        if subtotal_val is not None and total_val is not None:
            try:
                diff = abs(Decimal(str(total_val)) - Decimal(str(subtotal_val)))
                if diff > Decimal("0.02"):
                    # More than 2 cents off — flag low confidence on total
                    self.total.confidence = min(self.total.confidence, 0.3)
            except Exception:
                pass
        return self


# ---------------------------------------------------------------------------
# Contract rule extraction
# ---------------------------------------------------------------------------


class WeightBreakRule(BaseModel):
    """One weight break tier from a contract."""

    max_kg: ExtractedField
    rate_per_kg: ExtractedField

    model_config = {"extra": "forbid"}


class AccessorialRuleOut(BaseModel):
    """One surcharge rule from a contract."""

    code: ExtractedField
    type: ExtractedField
    value: ExtractedField
    approved: ExtractedField = Field(default_factory=lambda: ExtractedField(value=True))

    model_config = {"extra": "forbid"}


class ContractExtraction(BaseModel):
    """Structured contract rules extracted from a rate agreement."""

    contract_id: ExtractedField
    carrier: ExtractedField
    lane_id: ExtractedField
    origin: ExtractedField
    destination: ExtractedField
    currency: ExtractedField
    valid_from: ExtractedField
    valid_to: ExtractedField
    weight_breaks: list[WeightBreakRule]
    fuel_surcharge_pct: ExtractedField
    accessorials: list[AccessorialRuleOut]
    raw_text_snippet: ExtractedField = Field(
        default_factory=lambda: ExtractedField(value=None),
        description="Short verbatim snippet for human review, not the full text.",
    )

    model_config = {"extra": "forbid"}
