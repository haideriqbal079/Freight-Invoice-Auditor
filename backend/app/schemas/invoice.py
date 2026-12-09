"""Invoice schemas."""

import uuid
from decimal import Decimal
from pydantic import BaseModel


class InvoiceBase(BaseModel):
    original_filename: str
    file_path: str
    file_type: str  # pdf | image | csv


class InvoiceCreate(InvoiceBase):
    agreement_id: str | None = None


class InvoiceOut(InvoiceBase):
    id: uuid.UUID
    client_id: uuid.UUID
    agreement_id: uuid.UUID | None = None
    status: str
    extracted_fields: dict | None = None
    confidence_score: Decimal | None = None

    model_config = {"from_attributes": True}
