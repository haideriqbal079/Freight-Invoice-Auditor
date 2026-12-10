"""Client (tenant) model — top-level data isolation boundary."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUID_PK, CreatedAt


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[UUID_PK]
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    api_key_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[CreatedAt]

    users: Mapped[list["User"]] = relationship(back_populates="client", cascade="all, delete-orphan")
    agreements: Mapped[list["Agreement"]] = relationship(cascade="all, delete-orphan")
    shipments: Mapped[list["Shipment"]] = relationship(cascade="all, delete-orphan")
    invoices: Mapped[list["Invoice"]] = relationship(cascade="all, delete-orphan")
    findings: Mapped[list["Finding"]] = relationship(cascade="all, delete-orphan")
    audit_logs: Mapped[list["AuditLog"]] = relationship(cascade="all, delete-orphan")
    file_uploads: Mapped[list["FileUpload"]] = relationship(cascade="all, delete-orphan")
    invite_tokens: Mapped[list["InviteToken"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )
    outbox: Mapped[list["Outbox"]] = relationship(cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Client(id={self.id}, slug={self.slug})>"
