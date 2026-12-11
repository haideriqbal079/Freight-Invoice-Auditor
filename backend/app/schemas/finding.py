"""Finding schemas."""

import uuid
from decimal import Decimal
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class FindingLineItem(BaseModel):
    line_number: int
    description: str | None = None
    weight: Decimal | None = None
    rate: Decimal | None = None
    amount: Decimal | None = None
    currency: str | None = None
    shipment_reference: str | None = None


class FindingRef(BaseModel):
    shipment_id: str | None = None
    contract_id: str | None = None
    weight_kg: str | None = None
    delivery_date: str | None = None


class FindingBase(BaseModel):
    invoice_id: uuid.UUID
    invoice_line_id: uuid.UUID | None = None
    shipment_id: uuid.UUID | None = None
    finding_type: str
    severity: str = "medium"
    expected_amount: Decimal | None = None
    billed_amount: Decimal | None = None
    at_risk_amount: Decimal | None = None
    currency: str | None = None
    contract_clause: str | None = None
    invoice_line_ref: dict | None = None
    shipment_ref: dict | None = None
    explanation: str | None = None
    confidence: Decimal | None = None


class FindingCreate(FindingBase):
    pass


class FindingOut(FindingBase):
    id: uuid.UUID
    client_id: uuid.UUID
    status: str
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class FindingReview(BaseModel):
    status: str  # open | disputed | credited | rejected
    reviewer_notes: str | None = None


class FindingListOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_line_id: uuid.UUID | None = None
    shipment_id: uuid.UUID | None = None
    finding_type: str
    severity: str
    expected_amount: Decimal | None = None
    billed_amount: Decimal | None = None
    at_risk_amount: Decimal | None = None
    currency: str | None = None
    contract_clause: str | None = None
    explanation: str | None = None
    confidence: Decimal | None = None
    status: str
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class FindingsListResponse(BaseModel):
    items: list[FindingListOut]
    total: int
    skip: int
    limit: int
