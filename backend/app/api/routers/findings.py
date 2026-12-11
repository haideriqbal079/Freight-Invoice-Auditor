"""Finding endpoints — list, detail, review."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.db.session import AsyncSession
from app.models.client import Client
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.user import User
from app.schemas.finding import (
    FindingListOut,
    FindingsListResponse,
    FindingReview,
    FindingOut,
)
from app.schemas.dispute import DisputeEmailCreate
from app.services.dispute import DisputeService

router = APIRouter()


def require_auditor_or_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in ("admin", "auditor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Auditor or admin role required",
        )
    return current_user


@router.get("", response_model=FindingsListResponse)
async def list_findings(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    finding_type: str | None = Query(None),
    severity: str | None = Query(None),
    status: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List findings for the current user's client with filters and pagination."""
    stmt = select(Finding).where(Finding.client_id == current_user.client_id)

    if finding_type:
        stmt = stmt.where(Finding.finding_type == finding_type)
    if severity:
        stmt = stmt.where(Finding.severity == severity)
    if status:
        stmt = stmt.where(Finding.status == status)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))

    result = await db.execute(stmt.offset(skip).limit(limit).order_by(Finding.created_at.desc()))
    items = result.scalars().all()

    return FindingsListResponse(
        items=[FindingListOut.model_validate(f) for f in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{finding_id}", response_model=FindingOut)
async def get_finding(
    finding_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single finding with full details."""
    result = await db.execute(
        select(Finding).where(
            Finding.id == finding_id, Finding.client_id == current_user.client_id
        )
    )
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")
    return FindingOut.model_validate(finding)


@router.post("/{finding_id}/review", response_model=FindingOut)
async def review_finding(
    finding_id: UUID,
    review: FindingReview,
    current_user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Review (approve/reject/credit) a finding. Auditor or admin only."""
    result = await db.execute(
        select(Finding).where(
            Finding.id == finding_id, Finding.client_id == current_user.client_id
        )
    )
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")

    finding.status = review.status
    finding.reviewed_by_user_id = current_user.id
    finding.reviewed_at = datetime.utcnow()
    await db.flush()
    await db.refresh(finding)
    return FindingOut.model_validate(finding)


@router.post("/{finding_id}/dispute", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_dispute_for_finding(
    finding_id: UUID,
    dispute_in: DisputeEmailCreate,
    current_user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Draft a dispute email for a finding. Auditor or admin only."""
    # Verify the finding belongs to this client
    result = await db.execute(
        select(Finding).where(
            Finding.id == finding_id, Finding.client_id == current_user.client_id
        )
    )
    finding = result.scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found")

    from app.services.dispute import DisputeService
    service = DisputeService(db)
    dispute = await service.create_dispute_email(
        finding_id=finding_id,
        invoice_id=finding.invoice_id,
        draft_subject=dispute_in.draft_subject,
        draft_body=dispute_in.draft_body,
    )
    return {"id": str(dispute.id), "status": dispute.status}
