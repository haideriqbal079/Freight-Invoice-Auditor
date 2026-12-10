"""LangGraph workflow state for Freight Invoice Auditor.

All money fields use Decimal.  The state is serializable for PostgreSQL
checkpointing.  Every field is Optional so the state can be partial when
resuming from a breakpoint.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID


class WorkflowStatus(str, Enum):
    INGESTING = "ingesting"
    EXTRACTING = "extracting"
    VALIDATING = "validating"
    MATCHING = "matching"
    AUDITING = "auditing"
    EVIDENCING = "evidencing"
    DRAFTING = "drafting"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    SENT = "sent"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"
    COMPLETED = "completed"


@dataclass
class WorkflowState:
    """Complete state of a single invoice audit workflow run."""

    # ---- Identity & isolation ----
    client_id: UUID
    invoice_id: Optional[UUID] = None
    user_id: Optional[UUID] = None  # human actor for approvals
    workflow_run_id: Optional[UUID] = None  # idempotency key

    # ---- Lifecycle ----
    status: str = WorkflowStatus.INGESTING.value
    error_message: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3

    # ---- LLM tracking (per-invoice limits) ----
    llm_calls: int = 0
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    llm_cost_usd: Decimal = field(default_factory=lambda: Decimal("0"))
    llm_cost_limit_usd: Decimal = field(default_factory=lambda: Decimal("5.00"))

    # ---- Data loaded from DB / extraction ----
    file_upload_id: Optional[UUID] = None
    agreement_id: Optional[UUID] = None
    contract_rules: Optional[dict] = None  # parsed JSONB rules from rate_agreements
    invoice_record: Optional[dict] = None  # serialized Invoice model
    invoice_lines: list[dict] = field(default_factory=list)  # serialized InvoiceLine models
    shipments: list[dict] = field(default_factory=list)  # serialized Shipment models

    # ---- Extraction results (Phase 4) ----
    extraction: Optional[dict] = None  # InvoiceExtraction model_dump()
    extraction_confidence: Optional[Decimal] = None
    extraction_needs_review: bool = False

    # ---- Audit results (Phase 3) ----
    findings: list[dict] = field(default_factory=list)  # Finding model_dump()
    total_at_risk_usd: Decimal = field(default_factory=lambda: Decimal("0"))

    # ---- Dispute email ----
    dispute_email_id: Optional[UUID] = None
    dispute_subject: Optional[str] = None
    dispute_body: Optional[str] = None
    dispute_status: str = "drafted"  # drafted | approved | sent | rejected
    edited_subject: Optional[str] = None
    edited_body: Optional[str] = None

    # ---- Human approval ----
    approval_action: Optional[str] = None  # approve | reject | edit
    approval_notes: Optional[str] = None
    approval_user_id: Optional[UUID] = None
    approval_timestamp: Optional[datetime] = None

    # ---- Audit trail ----
    audit_actions: list[dict] = field(default_factory=list)  # {action, user, before, after, ts}

    # ---- Derived ----
    needs_human_review: bool = False

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def add_audit_action(
        self,
        action: str,
        user_id: Optional[UUID],
        before: Optional[dict] = None,
        after: Optional[dict] = None,
    ) -> None:
        """Append an audit-log entry to the state."""
        self.audit_actions.append(
            {
                "action": action,
                "user_id": str(user_id) if user_id else None,
                "before": before,
                "after": after,
                "ts": datetime.now(timezone.utc).isoformat(),
            }
        )

    def can_afford_llm_call(self, estimated_cost_usd: Decimal) -> bool:
        """Return True if the LLM cost limit has not been exceeded."""
        return (self.llm_cost_usd + estimated_cost_usd) <= self.llm_cost_limit_usd

    def record_llm_call(
        self,
        input_tokens: int,
        output_tokens: int,
        cost_usd: Decimal,
    ) -> None:
        """Record an LLM call for tracking and limit enforcement."""
        self.llm_calls += 1
        self.llm_input_tokens += input_tokens
        self.llm_output_tokens += output_tokens
        self.llm_cost_usd += cost_usd

    @property
    def is_terminal(self) -> bool:
        return self.status in (
            WorkflowStatus.COMPLETED.value,
            WorkflowStatus.FAILED.value,
            WorkflowStatus.NEEDS_REVIEW.value,
        )