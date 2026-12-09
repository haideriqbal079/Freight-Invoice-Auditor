"""Shipment record — one row per shipment, linked to a rate agreement."""

import uuid
from decimal import Decimal
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONB_OR_JSON, UUID_PK, CreatedAt
from app.models.finding import Finding  # noqa: F401
from app.models.invoice_line import InvoiceLine  # noqa: F401


class Shipment(Base):
    __tablename__ = "shipments"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agreement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rate_agreements.id", ondelete="SET NULL"),
        nullable=True,
    )
    # External reference id from the client's shipment system.
    shipment_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    lane: Mapped[str | None] = mapped_column(String(200), nullable=True)
    origin: Mapped[str | None] = mapped_column(String(200), nullable=True)
    destination: Mapped[str | None] = mapped_column(String(200), nullable=True)
    weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    weight_unit: Mapped[str | None] = mapped_column(String(20), nullable=True)  # kg | lb
    pieces: Mapped[int | None] = mapped_column(nullable=True)
    pickup_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    base_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    surcharges: Mapped[dict | None] = mapped_column(JSONB_OR_JSON, nullable=True)
    total_expected: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    created_at: Mapped[CreatedAt]

    agreement: Mapped["Agreement"] = relationship(back_populates="shipments")
    invoice_lines: Mapped[list["InvoiceLine"]] = relationship(
        back_populates="shipment",
        foreign_keys=[InvoiceLine.matched_shipment_id],
    )
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="shipment",
        foreign_keys=[Finding.shipment_id],
    )

    __table_args__ = (
        # Ensure shipment_id is unique within a client.
        sa.UniqueConstraint("client_id", "shipment_id", name="uq_shipments_client_id_shipment_id"),
        # Composite unique so findings can FK-reference (id, client_id).
        sa.UniqueConstraint("id", "client_id", name="uq_shipments_id_client_id"),
    )

    def __repr__(self) -> str:
        return f"<Shipment(id={self.id}, shipment_id={self.shipment_id}, client_id={self.client_id})>"
