"""Dashboard summary endpoint."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID
from decimal import Decimal
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, and_, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.db.session import AsyncSession
from app.models.invoice import Invoice
from app.models.finding import Finding
from app.schemas.dashboard import DashboardSummary

router = APIRouter()


@router.get("/summary", response_model=DashboardSummary)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get dashboard summary statistics for the current user's client."""
    client_id = current_user.client_id

    # Total invoices
    total_invoices = await db.scalar(
        select(func.count(Invoice.id)).where(Invoice.client_id == client_id)
    ) or 0

    # Findings by status
    findings_result = await db.execute(
        select(
            Finding.status,
            func.count(Finding.id),
            func.coalesce(func.sum(Finding.at_risk_amount), Decimal("0")),
        )
        .where(Finding.client_id == client_id)
        .group_by(Finding.status)
    )
    findings_by_status = {}
    total_findings = 0
    total_at_risk = Decimal("0")
    for status, count, at_risk in findings_result.all():
        findings_by_status[status] = count
        total_findings += count
        if at_risk:
            total_at_risk += Decimal(str(at_risk))

    open_findings = findings_by_status.get("open", 0)
    disputed_findings = findings_by_status.get("disputed", 0)
    credited_findings = findings_by_status.get("credited", 0)
    rejected_findings = findings_by_status.get("rejected", 0)

    # Findings by type
    findings_by_type_result = await db.execute(
        select(Finding.finding_type, func.count(Finding.id))
        .where(Finding.client_id == client_id)
        .group_by(Finding.finding_type)
    )
    findings_by_type = {row[0]: row[1] for row in findings_by_type_result.all()}

    # Findings by severity
    findings_by_severity_result = await db.execute(
        select(Finding.severity, func.count(Finding.id))
        .where(Finding.client_id == client_id)
        .group_by(Finding.severity)
    )
    findings_by_severity = {row[0]: row[1] for row in findings_by_severity_result.all()}

    # Invoices by status
    invoices_by_status_result = await db.execute(
        select(Invoice.status, func.count(Invoice.id))
        .where(Invoice.client_id == client_id)
        .group_by(Invoice.status)
    )
    invoices_by_status = {row[0]: row[1] for row in invoices_by_status_result.all()}

    # Recent findings
    recent_findings_result = await db.execute(
        select(Finding)
        .where(Finding.client_id == client_id)
        .order_by(Finding.created_at.desc())
        .limit(10)
    )
    recent_findings = []
    for f in recent_findings_result.scalars().all():
        recent_findings.append(
            {
                "id": str(f.id),
                "invoice_id": str(f.invoice_id),
                "finding_type": f.finding_type,
                "severity": f.severity,
                "at_risk_amount": str(f.at_risk_amount) if f.at_risk_amount else None,
                "currency": f.currency,
                "status": f.status,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
        )

    # Monthly trend (last 6 months)
    six_months_ago = date.today() - timedelta(days=180)
    monthly_trend_result = await db.execute(
        select(
            cast(Finding.created_at, Date),
            func.count(Finding.id),
        )
        .where(Finding.client_id == client_id)
        .where(Finding.created_at >= six_months_ago)
        .group_by(cast(Finding.created_at, Date))
        .order_by(cast(Finding.created_at, Date))
    )
    monthly_trend = [
        {"date": row[0].isoformat() if row[0] else None, "count": row[1]}
        for row in monthly_trend_result.all()
    ]

    return DashboardSummary(
        total_invoices=total_invoices,
        total_findings=total_findings,
        open_findings=open_findings,
        disputed_findings=disputed_findings,
        credited_findings=credited_findings,
        rejected_findings=rejected_findings,
        total_at_risk=total_at_risk,
        findings_by_type=findings_by_type,
        findings_by_severity=findings_by_severity,
        recent_findings=recent_findings,
        invoices_by_status=invoices_by_status,
        monthly_trend=monthly_trend,
    )
