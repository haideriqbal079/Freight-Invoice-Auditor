"""Dispute email endpoints — draft, approve, reject, edit."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.db.session import AsyncSession
from app.models.client import Client
from app.models.dispute_email import DisputeEmail
from app.models.finding import Finding
from app.schemas.dispute import (
    DisputeEmailCreate,
    DisputeEmailOut,
    DisputeEmailListOut,
    DisputeEmailApprove,
    DisputeEmailEdit,
    DisputeListResponse,
)
from app.services.dispute import DisputeService

router = APIRouter()


def require_auditor_or_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in ("admin", "auditor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Auditor or admin role required",
        )
    return current_user


@router.get("", response_model=DisputeListResponse)
async def list_disputes(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List dispute emails for the current user's client."""
    stmt = select(DisputeEmail).join(Finding).where(Finding.client_id == current_user.client_id)

    if status:
        stmt = stmt.where(DisputeEmail.status == status)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))

    result = await db.execute(
        stmt.offset(skip).limit(limit).order_by(DisputeEmail.created_at.desc())
    )
    items = result.scalars().all()

    return DisputeListResponse(
        items=[DisputeEmailListOut.model_validate(d) for d in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{dispute_id}", response_model=DisputeEmailOut)
async def get_dispute(
    dispute_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single dispute email draft."""
    result = await db.execute(
        select(DisputeEmail)
        .join(Finding)
        .where(
            DisputeEmail.id == dispute_id,
            Finding.client_id == current_user.client_id,
        )
    )
    dispute = result.scalar_one_or_none()
    if not dispute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    return DisputeEmailOut.model_validate(dispute)


@router.post("/{dispute_id}/approve", response_model=DisputeEmailOut)
async def approve_dispute(
    dispute_id: UUID,
    review: DisputeEmailApprove,
    current_user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Approve a dispute email draft. Auditor or admin only."""
    result = await db.execute(
        select(DisputeEmail)
        .join(Finding)
        .where(
            DisputeEmail.id == dispute_id,
            Finding.client_id == current_user.client_id,
        )
    )
    dispute = result.scalar_one_or_none()
    if not dispute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    if dispute.status != "drafted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve dispute with status {dispute.status}",
        )

    dispute.status = review.status
    dispute.approved_by_user_id = current_user.id
    dispute.approved_at = datetime.utcnow()
    await db.flush()
    await db.refresh(dispute)
    return DisputeEmailOut.model_validate(dispute)


@router.post("/{dispute_id}/reject", response_model=DisputeEmailOut)
async def reject_dispute(
    dispute_id: UUID,
    review: DisputeEmailApprove,
    current_user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reject a dispute email draft. Auditor or admin only."""
    result = await db.execute(
        select(DisputeEmail)
        .join(Finding)
        .where(
            DisputeEmail.id == dispute_id,
            Finding.client_id == current_user.client_id,
        )
    )
    dispute = result.scalar_one_or_none()
    if not dispute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    if dispute.status != "drafted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot reject dispute with status {dispute.status}",
        )

    dispute.status = "rejected"
    dispute.approved_by_user_id = current_user.id
    dispute.approved_at = datetime.utcnow()
    await db.flush()
    await db.refresh(dispute)
    return DisputeEmailOut.model_validate(dispute)


@router.post("/{dispute_id}/edit", response_model=DisputeEmailOut)
async def edit_dispute(
    dispute_id: UUID,
    edit: DisputeEmailEdit,
    current_user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Edit a dispute email draft. Auditor or admin only."""
    result = await db.execute(
        select(DisputeEmail)
        .join(Finding)
        .where(
            DisputeEmail.id == dispute_id,
            Finding.client_id == current_user.client_id,
        )
    )
    dispute = result.scalar_one_or_none()
    if not dispute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")

    if dispute.status != "drafted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot edit dispute with status {dispute.status}",
        )

    dispute.draft_subject = edit.draft_subject
    dispute.draft_body = edit.draft_body
    await db.flush()
    await db.refresh(dispute)
    return DisputeEmailOut.model_validate(dispute)
