"""Invoice schemas."""

import uuid
from decimal import Decimal
from datetime import date, datetime
from typing import Any
from pydantic import BaseModel, Field


class InvoiceLineBase(BaseModel):
    line_number: int
    description: str | None = None
    weight: Decimal | None = None
    weight_unit: str | None = None
    rate: Decimal | None = None
    amount: Decimal | None = None
    currency: str | None = None
    shipment_reference: str | None = None


class InvoiceLineCreate(InvoiceLineBase):
    pass


class InvoiceLineOut(InvoiceLineBase):
    id: uuid.UUID
    invoice_id: uuid.UUID
    matched_shipment_id: uuid.UUID | None = None
    status: str
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class InvoiceBase(BaseModel):
    original_filename: str
    file_path: str
    file_type: str  # pdf | image | csv


class InvoiceCreate(BaseModel):
    agreement_id: uuid.UUID | None = None


class InvoiceOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    agreement_id: uuid.UUID | None = None
    original_filename: str
    file_path: str
    file_type: str
    status: str  # uploaded | extracted | matched | findings_review | disputed | archived
    extracted_fields: dict | None = None
    confidence_score: Decimal | None = None
    raw_extraction: dict | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class InvoiceListOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    agreement_id: uuid.UUID | None = None
    original_filename: str
    file_type: str
    status: str
    confidence_score: Decimal | None = None
    total_billed: Decimal | None = None
    findings_count: int = 0
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class InvoiceListResponse(BaseModel):
    items: list[InvoiceListOut]
    total: int
    skip: int
    limit: int
