"""Agreement endpoints — list, confirm, reject contract rules."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.db.session import AsyncSession
from app.models.client import Client
from app.models.agreement import Agreement
from app.models.user import User
from app.schemas.agreement import AgreementOut, AgreementConfirm

router = APIRouter()


def require_admin_or_auditor(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in ("admin", "auditor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or auditor role required",
        )
    return current_user


@router.get("", response_model=list[AgreementOut])
async def list_agreements(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List rate agreements for the current user's client."""
    result = await db.execute(
        select(Agreement).where(Agreement.client_id == current_user.client_id)
    )
    agreements = result.scalars().all()
    return [AgreementOut.model_validate(a) for a in agreements]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AgreementOut)
async def create_agreement(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a placeholder agreement (placeholder for future upload flow)."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Use /auth/bootstrap or upload endpoint to create agreements",
    )


@router.post("/{agreement_id}/confirm", response_model=AgreementOut)
async def confirm_agreement(
    agreement_id: UUID,
    review: AgreementConfirm,
    current_user: User = Depends(require_admin_or_auditor),
    db: AsyncSession = Depends(get_db),
):
    """Confirm a rate agreement. Admin or auditor only."""
    result = await db.execute(
        select(Agreement).where(
            Agreement.id == agreement_id, Agreement.client_id == current_user.client_id
        )
    )
    agreement = result.scalar_one_or_none()
    if not agreement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agreement not found")

    agreement.status = review.status or "confirmed"
    agreement.reviewed_by_user_id = current_user.id
    agreement.reviewed_at = datetime.utcnow()
    if review.parsed_rules:
        agreement.parsed_rules = review.parsed_rules
    await db.flush()
    await db.refresh(agreement)
    return AgreementOut.model_validate(agreement)


@router.post("/{agreement_id}/reject", response_model=AgreementOut)
async def reject_agreement(
    agreement_id: UUID,
    review: AgreementConfirm,
    current_user: User = Depends(require_admin_or_auditor),
    db: AsyncSession = Depends(get_db),
):
    """Reject a rate agreement. Admin or auditor only."""
    result = await db.execute(
        select(Agreement).where(
            Agreement.id == agreement_id, Agreement.client_id == current_user.client_id
        )
    )
    agreement = result.scalar_one_or_none()
    if not agreement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agreement not found")

    agreement.status = "rejected"
    agreement.reviewed_by_user_id = current_user.id
    agreement.reviewed_at = datetime.utcnow()
    if review.parsed_rules:
        agreement.parsed_rules = review.parsed_rules
    await db.flush()
    await db.refresh(agreement)
    return AgreementOut.model_validate(agreement)
