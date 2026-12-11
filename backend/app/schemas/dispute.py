"""Dispute email schemas."""

import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class DisputeEmailBase(BaseModel):
    draft_subject: str
    draft_body: str


class DisputeEmailCreate(BaseModel):
    finding_id: uuid.UUID
    draft_subject: str
    draft_body: str


class DisputeEmailOut(BaseModel):
    id: uuid.UUID
    finding_id: uuid.UUID
    invoice_id: uuid.UUID
    draft_subject: str
    draft_body: str
    status: str  # drafted | approved | sent | rejected
    approved_by_user_id: uuid.UUID | None = None
    approved_at: datetime | None = None
    sent_at: datetime | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class DisputeEmailListOut(BaseModel):
    id: uuid.UUID
    finding_id: uuid.UUID
    invoice_id: uuid.UUID
    draft_subject: str
    draft_body: str
    status: str
    approved_by_user_id: uuid.UUID | None = None
    approved_at: datetime | None = None
    sent_at: datetime | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class DisputeEmailApprove(BaseModel):
    status: str  # approved | rejected
    notes: str | None = None


class DisputeEmailEdit(BaseModel):
    draft_subject: str
    draft_body: str


class DisputeListResponse(BaseModel):
    items: list[DisputeEmailListOut]
    total: int
    skip: int
    limit: int
