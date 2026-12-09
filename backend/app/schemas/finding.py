"""Finding schemas."""

import uuid
from decimal import Decimal
from pydantic import BaseModel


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
    reviewed_by_user_id: str | None = None
    reviewed_at: str | None = None

    model_config = {"from_attributes": True}


class FindingReview(BaseModel):
    status: str  # open | disputed | credited | rejected
    reviewer_notes: str | None = None
