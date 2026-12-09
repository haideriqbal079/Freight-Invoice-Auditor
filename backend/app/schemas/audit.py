"""Audit log schemas."""

import uuid

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    user_id: uuid.UUID | None = None
    action: str
    entity_type: str | None = None
    entity_id: str | None = None
    old_value: dict | None = None
    new_value: dict | None = None
    created_at: str | None = None

    model_config = {"from_attributes": True}
