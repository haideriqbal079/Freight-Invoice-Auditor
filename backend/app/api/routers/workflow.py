"""Workflow API endpoints — human approval for dispute emails."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_current_user, get_db
from app.db.session import AsyncSession
from app.workflow.service import WorkflowService

router = APIRouter()

# Module-level service instance (created lazily)
_service: Optional[WorkflowService] = None


def get_workflow_service() -> WorkflowService:
    global _service
    if _service is None:
        _service = WorkflowService()
    return _service


@router.post("/{invoice_id}/run", status_code=status.HTTP_202_ACCEPTED)
async def run_workflow_endpoint(
    invoice_id: UUID,
    user_id: Optional[UUID] = None,
    service: WorkflowService = Depends(get_workflow_service),
    db: AsyncSession = Depends(get_db),
):
    """Start the audit workflow for an invoice.

    Returns the final state or an interrupt indicator if human approval is needed.
    """
    # Get client_id from the authenticated user's context
    from app.models.user import User
    from sqlalchemy import select

    result = await db.execute(select(User).where(User.id == user_id)) if user_id else None
    current_user = result.scalar_one_or_none() if result else None
    client_id = current_user.client_id if current_user else None

    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to determine client context",
        )

    final_state = await service.run(client_id, invoice_id, user_id=user_id)

    if service.is_interrupted(final_state):
        return {
            "status": "awaiting_approval",
            "thread_id": final_state.get("workflow_run_id"),
            "invoice_id": str(invoice_id),
            "dispute_subject": final_state.get("dispute_subject"),
            "dispute_body": final_state.get("dispute_body"),
            "findings": final_state.get("findings"),
            "at_risk": final_state.get("total_at_risk_usd"),
            "message": "Human approval required for dispute email",
        }

    return {
        "status": final_state.get("status"),
        "invoice_id": str(invoice_id),
        "findings": final_state.get("findings"),
        "at_risk": str(final_state.get("total_at_risk_usd", "0")),
        "dispute_email_id": str(final_state.get("dispute_email_id")) if final_state.get("dispute_email_id") else None,
        "message": "Workflow completed",
    }


@router.post("/{thread_id}/approve")
async def approve_dispute(
    thread_id: str,
    user_id: UUID,
    notes: Optional[str] = None,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Approve a dispute email draft.  No auto-send — goes to dry-run outbox."""
    final_state = await service.resume(
        thread_id=thread_id,
        user_id=user_id,
        action="approved",
        notes=notes,
    )
    return {
        "status": final_state.get("status"),
        "dispute_email_id": str(final_state.get("dispute_email_id")) if final_state.get("dispute_email_id") else None,
        "message": "Dispute approved and queued for dry-run send",
    }


@router.post("/{thread_id}/reject")
async def reject_dispute(
    thread_id: str,
    user_id: UUID,
    notes: Optional[str] = None,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Reject a dispute email draft."""
    final_state = await service.resume(
        thread_id=thread_id,
        user_id=user_id,
        action="rejected",
        notes=notes,
    )
    return {
        "status": final_state.get("status"),
        "message": "Dispute rejected",
    }


@router.post("/{thread_id}/edit")
async def edit_dispute(
    thread_id: str,
    user_id: UUID,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    notes: Optional[str] = None,
    service: WorkflowService = Depends(get_workflow_service),
):
    """Edit a dispute email draft and re-submit for approval."""
    final_state = await service.resume(
        thread_id=thread_id,
        user_id=user_id,
        action="edit",
        notes=notes,
        edited_subject=subject,
        edited_body=body,
    )
    return {
        "status": final_state.get("status"),
        "dispute_subject": final_state.get("dispute_subject"),
        "dispute_body": final_state.get("dispute_body"),
        "message": "Dispute updated",
    }
