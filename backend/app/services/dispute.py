"""Dispute email service — draft, approve, send (dry-run)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.dispute_email import DisputeEmail
from app.models.outbox import Outbox
from app.models.finding import Finding
from app.models.invoice import Invoice


class DisputeService:
    """Service for drafting, approving, and dispatching dispute emails."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_dispute_email(
        self,
        finding_id: UUID,
        invoice_id: UUID,
        draft_subject: str,
        draft_body: str,
    ) -> DisputeEmail:
        """Create a dispute email draft. Status is always 'drafted' initially."""
        dispute = DisputeEmail(
            id=uuid4(),
            finding_id=finding_id,
            invoice_id=invoice_id,
            draft_subject=draft_subject,
            draft_body=draft_body,
            status="drafted",
        )
        self.session.add(dispute)
        await self.session.flush()
        await self.session.refresh(dispute)
        return dispute

    async def approve_dispute(
        self,
        dispute_id: UUID,
        user_id: UUID,
    ) -> DisputeEmail:
        """Approve a dispute draft. Status changes to 'approved'."""
        result = await self.session.execute(
            select(DisputeEmail).where(DisputeEmail.id == dispute_id)
        )
        dispute = result.scalar_one_or_none()
        if not dispute:
            raise ValueError(f"Dispute email {dispute_id} not found")
        if dispute.status != "drafted":
            raise ValueError(f"Cannot approve dispute with status {dispute.status}")
        dispute.status = "approved"
        dispute.approved_by_user_id = user_id
        dispute.approved_at = datetime.utcnow()
        await self.session.flush()
        await self.session.refresh(dispute)
        return dispute

    async def reject_dispute(
        self,
        dispute_id: UUID,
        user_id: UUID,
    ) -> DisputeEmail:
        """Reject a dispute draft."""
        result = await self.session.execute(
            select(DisputeEmail).where(DisputeEmail.id == dispute_id)
        )
        dispute = result.scalar_one_or_none()
        if not dispute:
            raise ValueError(f"Dispute email {dispute_id} not found")
        if dispute.status != "drafted":
            raise ValueError(f"Cannot reject dispute with status {dispute.status}")
        dispute.status = "rejected"
        dispute.approved_by_user_id = user_id
        dispute.approved_at = datetime.utcnow()
        await self.session.flush()
        await self.session.refresh(dispute)
        return dispute

    async def send_dispute_dry_run(
        self,
        dispute_id: UUID,
    ) -> Outbox:
        """Draft-only: write to outbox table. Never actually sends via SMTP."""
        result = await self.session.execute(
            select(DisputeEmail).where(DisputeEmail.id == dispute_id)
        )
        dispute = result.scalar_one_or_none()
        if not dispute:
            raise ValueError(f"Dispute email {dispute_id} not found")
        if dispute.status != "approved":
            raise ValueError(f"Cannot send dispute with status {dispute.status}")

        result = await self.session.execute(
            select(Finding).where(Finding.id == dispute.finding_id)
        )
        finding = result.scalar_one_or_none()
        if not finding:
            raise ValueError(f"Finding {dispute.finding_id} not found")

        outbox = Outbox(
            id=UUID(bytes=bytes(uuid.uuid4())),
            client_id=finding.client_id,
            dispute_email_id=dispute.id,
            finding_id=finding.id,
            subject=dispute.draft_subject,
            body=dispute.draft_body,
            status="sent",
            dry_run=True,
            sent_at=datetime.utcnow(),
        )
        self.session.add(outbox)
        dispute.sent_at = datetime.utcnow()
        await self.session.flush()
        await self.session.refresh(outbox)
        return outbox


import uuid
