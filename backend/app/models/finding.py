"""Finding — a detected billing error with proof and amounts."""

import uuid
from decimal import Decimal
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONB_OR_JSON, UUID_PK, CreatedAt


class Finding(Base):
    __tablename__ = "findings"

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
    invoice_line_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invoice_lines.id", ondelete="SET NULL"),
        nullable=True,
    )
    shipment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="SET NULL"),
        nullable=True,
    )
    finding_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    # wrong_rate | wrong_weight | unapproved_surcharge | miscalculated_surcharge |
    # expired_rate | duplicate_billing | arithmetic_error | shipment_not_found
    severity: Mapped[str] = mapped_column(String(30), default="medium", nullable=False)
    expected_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    billed_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    at_risk_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    contract_clause: Mapped[str | None] = mapped_column(Text, nullable=True)
    invoice_line_ref: Mapped[dict | None] = mapped_column(JSONB_OR_JSON, nullable=True)
    shipment_ref: Mapped[dict | None] = mapped_column(JSONB_OR_JSON, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="open", nullable=False, index=True
    )  # open | disputed | credited | rejected
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[CreatedAt]

    client: Mapped["Client"] = relationship(back_populates="findings")
    invoice: Mapped["Invoice"] = relationship(back_populates="findings", foreign_keys=[invoice_id])
    shipment: Mapped["Shipment | None"] = relationship(
        back_populates="findings", foreign_keys=[shipment_id]
    )
    dispute_email: Mapped["DisputeEmail | None"] = relationship(
        back_populates="finding", uselist=False, cascade="all, delete-orphan"
    )
    outbox_record: Mapped["Outbox | None"] = relationship(
        back_populates="finding", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        # Composite FKs enforce client matching across related parent records.
        sa.ForeignKeyConstraint(
            ["invoice_id", "client_id"],
            ["invoices.id", "invoices.client_id"],
            ondelete="CASCADE",
            name="fk_findings_invoice_client",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_line_id", "client_id"],
            ["invoice_lines.id", "invoice_lines.client_id"],
            ondelete="SET NULL",
            name="fk_findings_invoice_line_client",
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id", "client_id"],
            ["shipments.id", "shipments.client_id"],
            ondelete="SET NULL",
            name="fk_findings_shipment_client",
        ),
    )

    def __repr__(self) -> str:
        return f"<Finding(id={self.id}, type={self.finding_type}, status={self.status})>"
