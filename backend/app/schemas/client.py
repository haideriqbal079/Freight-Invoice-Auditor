"""Client schemas."""

import uuid

from pydantic import BaseModel


class ClientBase(BaseModel):
    name: str
    slug: str


class ClientCreate(ClientBase):
    pass


class ClientOut(ClientBase):
    id: uuid.UUID
    is_active: bool

    model_config = {"from_attributes": True}
