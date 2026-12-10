"""Outbox — dry-run dispute email records (never actually sent via SMTP)."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUID_PK, CreatedAt


class Outbox(Base):
    """Dry-run outbox — dispute emails written here instead of being sent via SMTP.

    status: queued | sent | failed
    """

    __tablename__ = "outbox"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dispute_email_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_emails.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("findings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="queued", nullable=False, index=True
    )  # queued | sent | failed
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[CreatedAt]

    client: Mapped["Client"] = relationship(back_populates="outbox")
    dispute_email: Mapped["DisputeEmail"] = relationship(
        back_populates="outbox_record"
    )
    finding: Mapped["Finding"] = relationship(back_populates="outbox_record")

    def __repr__(self) -> str:
        return f"<Outbox(id={self.id}, status={self.status}, dry_run={self.dry_run})>"
