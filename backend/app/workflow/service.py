"""Workflow service — high-level API for running and resuming audits."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from app.db.session import AsyncSessionLocal
from app.llm.factory import get_llm_provider
from app.extraction.service import ExtractionService
from app.workflow.graph import build_workflow, run_workflow, resume_workflow
from app.workflow.nodes import NodeDeps
from app.workflow.state import WorkflowState, WorkflowStatus
from app.audit.engine import AuditEngine


class WorkflowService:
    """Orchestrates LangGraph workflows for freight invoice auditing.

    Each public method creates a fresh async DB session, runs/resumes the
    graph, and closes the session.  The compiled graph (with PostgreSQL
    checkpointer) is cached on the instance.
    """

    def __init__(
        self,
        llm_provider=None,
        extraction_service=None,
        audit_engine=None,
    ):
        self.llm_provider = llm_provider or get_llm_provider()
        self.extraction_service = extraction_service
        from app.extraction.service import ExtractionService as _ES

        if self.extraction_service is None:
            self.extraction_service = _ES(provider=self.llm_provider)
        self.audit_engine = audit_engine or AuditEngine()
        self._graph = None
        self._deps = None

    @property
    def deps(self) -> NodeDeps:
        if self._deps is None:
            self._deps = NodeDeps(
                session_factory=AsyncSessionLocal,
                llm_provider=self.llm_provider,
                extraction_service=self.extraction_service,
                audit_engine=self.audit_engine,
            )
        return self._deps

    @property
    def graph(self):
        if self._graph is None:
            self._graph = build_workflow(self.deps)
        return self._graph

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        client_id: UUID,
        invoice_id: UUID,
        user_id: Optional[UUID] = None,
        thread_id: Optional[str] = None,
    ) -> dict:
        """Start (or resume) a workflow for an invoice.

        Returns the final state dict from the graph.
        """
        return run_workflow(
            self.graph,
            self.deps,
            client_id=client_id,
            invoice_id=invoice_id,
            user_id=user_id,
            thread_id=thread_id,
        )

    async def resume(
        self,
        thread_id: str,
        user_id: UUID,
        action: str,
        notes: Optional[str] = None,
        edited_subject: Optional[str] = None,
        edited_body: Optional[str] = None,
    ) -> dict:
        """Resume a paused workflow after human approval/reject/edit."""
        return resume_workflow(
            self.graph,
            self.deps,
            thread_id=thread_id,
            user_id=user_id,
            action=action,
            notes=notes,
            edited_subject=edited_subject,
            edited_body=edited_body,
        )

    def is_interrupted(self, state: dict) -> bool:
        """Check if a graph result indicates a pending human approval."""
        return state.get("__interrupt__") is not None or state.get(
            "status"
        ) == WorkflowStatus.AWAITING_APPROVAL.value
