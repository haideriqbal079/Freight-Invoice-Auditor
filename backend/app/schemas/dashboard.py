"""Dashboard summary schemas."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field


class DashboardSummary(BaseModel):
    total_invoices: int
    total_findings: int
    open_findings: int
    disputed_findings: int
    credited_findings: int
    rejected_findings: int
    total_at_risk: Decimal
    findings_by_type: dict[str, int]
    findings_by_severity: dict[str, int]
    recent_findings: list[dict] = []
    invoices_by_status: dict[str, int]
    monthly_trend: list[dict] = []


class FindingSummary(BaseModel):
    id: UUID
    invoice_id: UUID
    finding_type: str
    severity: str
    at_risk_amount: Decimal | None = None
    currency: str | None = None
    status: str
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
