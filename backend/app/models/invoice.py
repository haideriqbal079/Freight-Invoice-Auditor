"""Invoice model — extracted fields and line items stored as JSONB."""

import sqlalchemy as sa
import uuid
from decimal import Decimal
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONB_OR_JSON, UUID_PK, CreatedAt
from app.models.invoice_line import InvoiceLine  # noqa: F401
from app.models.dispute_email import DisputeEmail  # noqa: F401
from app.models.finding import Finding  # noqa: F401


class Invoice(Base):
    __tablename__ = "invoices"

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
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf | image | csv
    status: Mapped[str] = mapped_column(
        String(50), default="uploaded", nullable=False
    )  # uploaded | extracted | matched | findings_review | disputed | archived
    extracted_fields: Mapped[dict | None] = mapped_column(JSONB_OR_JSON, nullable=True)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    raw_extraction: Mapped[dict | None] = mapped_column(JSONB_OR_JSON, nullable=True)
    created_at: Mapped[CreatedAt]

    agreement: Mapped["Agreement"] = relationship(back_populates="invoices")
    invoice_lines: Mapped[list["InvoiceLine"]] = relationship(
        back_populates="invoice",
        foreign_keys=[InvoiceLine.invoice_id],
        cascade="all, delete-orphan",
    )
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="invoice",
        foreign_keys=[Finding.invoice_id],
        cascade="all, delete-orphan",
    )
    dispute_emails: Mapped[list["DisputeEmail"]] = relationship(
        back_populates="invoice",
        foreign_keys=[DisputeEmail.invoice_id],
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        # Composite unique so invoice_lines can FK-reference (id, client_id).
        sa.UniqueConstraint("id", "client_id", name="uq_invoices_id_client_id"),
    )

    def __repr__(self) -> str:
        return f"<Invoice(id={self.id}, status={self.status}, client_id={self.client_id})>"
