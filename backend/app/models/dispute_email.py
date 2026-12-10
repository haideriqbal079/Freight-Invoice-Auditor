"""Dispute email draft — never sent without human approval."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUID_PK, CreatedAt


class DisputeEmail(Base):
    __tablename__ = "dispute_emails"

    id: Mapped[UUID_PK]
    finding_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("findings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=False,
    )
    draft_subject: Mapped[str] = mapped_column(String(500), nullable=False)
    draft_body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="drafted", nullable=False, index=True
    )  # drafted | approved | sent | rejected
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[CreatedAt]

    finding: Mapped["Finding"] = relationship(back_populates="dispute_email")
    invoice: Mapped["Invoice"] = relationship(back_populates="dispute_emails")
    outbox_record: Mapped["Outbox | None"] = relationship(
        back_populates="dispute_email", uselist=False, cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<DisputeEmail(id={self.id}, status={self.status})>"
