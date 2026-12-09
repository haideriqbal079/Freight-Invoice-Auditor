"""Authentication schemas."""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    """Registration using a single-use invite token."""

    email: EmailStr
    password: str = Field(min_length=8)
    token: str  # raw invite token (presented once at invite creation)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    is_active: bool
    client_id: uuid.UUID

    model_config = {"from_attributes": True}


# --- Invite token schemas ---


class InviteCreate(BaseModel):
    email: EmailStr
    expires_in_hours: int = Field(72, ge=1, le=720)


class InviteTokenOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    email: str
    expires_at: datetime
    used_at: datetime | None = None
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
    # raw_token is returned only at creation time
    raw_token: str | None = None

    model_config = {"from_attributes": True}


# --- Bootstrap (first client + first admin) ---


class BootstrapCreate(BaseModel):
    client_name: str
    client_slug: str
    admin_email: EmailStr
    admin_password: str = Field(min_length=8)
