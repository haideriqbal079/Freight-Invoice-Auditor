"""Rate agreement model — parsed contract rules stored as JSONB."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONB_OR_JSON, UUID_PK, CreatedAt


class Agreement(Base):
    __tablename__ = "rate_agreements"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="pending_review", nullable=False
    )  # pending_review | confirmed | rejected
    parsed_rules: Mapped[dict | None] = mapped_column(JSONB_OR_JSON, nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[CreatedAt]
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="agreement")
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="agreement")

    def __repr__(self) -> str:
        return f"<Agreement(id={self.id}, status={self.status}, client_id={self.client_id})>"
