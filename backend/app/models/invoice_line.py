"""Invoice line item — matched to a shipment record."""

import sqlalchemy as sa
import uuid
from decimal import Decimal
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUID_PK, CreatedAt


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    line_number: Mapped[int] = mapped_column(nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    matched_shipment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(30), default="unmatched", nullable=False
    )  # matched | unmatched | under_review
    created_at: Mapped[CreatedAt]

    invoice: Mapped["Invoice"] = relationship(
        back_populates="invoice_lines", foreign_keys=[invoice_id]
    )
    shipment: Mapped["Shipment | None"] = relationship(
        back_populates="invoice_lines", foreign_keys=[matched_shipment_id]
    )

    __table_args__ = (
        # Composite FK enforces that the invoice_line's client matches the invoice's client.
        sa.ForeignKeyConstraint(
            ["invoice_id", "client_id"],
            ["invoices.id", "invoices.client_id"],
            ondelete="CASCADE",
            name="fk_invoice_lines_invoice_client",
        ),
        # Composite FK enforces that a matched shipment belongs to the same client.
        sa.ForeignKeyConstraint(
            ["matched_shipment_id", "client_id"],
            ["shipments.id", "shipments.client_id"],
            ondelete="SET NULL",
            name="fk_invoice_lines_shipment_client",
        ),
        # Composite unique so findings can FK-reference (id, client_id).
        sa.UniqueConstraint("id", "client_id", name="uq_invoice_lines_id_client_id"),
    )

    def __repr__(self) -> str:
        return f"<InvoiceLine(id={self.id}, line_number={self.line_number}, invoice_id={self.invoice_id})>"
