"""Dispute email schemas."""

import uuid

from pydantic import BaseModel


class DisputeEmailOut(BaseModel):
    id: uuid.UUID
    finding_id: uuid.UUID
    invoice_id: uuid.UUID
    draft_subject: str
    draft_body: str
    status: str
    approved_by_user_id: str | None = None
    approved_at: str | None = None

    model_config = {"from_attributes": True}


class DisputeEmailDraft(BaseModel):
    finding_id: str
    draft_subject: str
    draft_body: str


class DisputeEmailApprove(BaseModel):
    status: str  # approved | rejected
