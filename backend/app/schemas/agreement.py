"""Rate agreement schemas."""

import uuid

from pydantic import BaseModel


class AgreementBase(BaseModel):
    original_filename: str
    file_path: str


class AgreementCreate(AgreementBase):
    pass


class AgreementOut(AgreementBase):
    id: uuid.UUID
    client_id: uuid.UUID
    status: str
    parsed_rules: dict | None = None
    reviewed_by_user_id: str | None = None
    reviewed_at: str | None = None

    model_config = {"from_attributes": True}


class AgreementConfirm(BaseModel):
    status: str  # confirmed | rejected
    parsed_rules: dict | None = None
