"""LangGraph workflow construction with PostgreSQL checkpointing."""

from __future__ import annotations

from typing import Any

from langgraph.graph import StateGraph, END

from app.workflow.checkpointer import PostgresCheckpointSaver
from app.workflow.nodes import (
    ingest_node,
    extract_node,
    validate_node,
    match_node,
    audit_node,
    evidence_node,
    draft_node,
    approval_node,
    send_node,
    status_node,
    error_node,
    NodeDeps,
)
from app.workflow.state import WorkflowState, WorkflowStatus


def build_workflow(deps) -> Any:
    """Build and compile the LangGraph workflow with PostgreSQL checkpointing.

    The checkpointer uses psycopg2 (sync) for persistence.  All business-logic
    DB access uses the async SQLAlchemy session factory in deps.
    """
    # PostgreSQL checkpointer for durable, resumable workflow state
    bind = deps.session_factory.kw.get("bind")
    pg_uri = str(bind).replace("+asyncpg", "") if bind else ""
    checkpointer_conn = __import__("psycopg2").connect(pg_uri, autocommit=True)
    checkpointer = PostgresCheckpointSaver(checkpointer_conn)

    builder = StateGraph(WorkflowState)

    builder.add_node("ingest", lambda s: ingest_node(s, deps))
    builder.add_node("extract", lambda s: extract_node(s, deps))
    builder.add_node("validate", lambda s: validate_node(s, deps))
    builder.add_node("match", lambda s: match_node(s, deps))
    builder.add_node("audit", lambda s: audit_node(s, deps))
    builder.add_node("evidence", lambda s: evidence_node(s, deps))
    builder.add_node("draft", lambda s: draft_node(s, deps))
    builder.add_node("approval", lambda s: approval_node(s, deps))
    builder.add_node("send", lambda s: send_node(s, deps))
    builder.add_node("status", lambda s: status_node(s, deps))
    builder.add_node("error", lambda s: error_node(s, deps))

    builder.add_edge("__start__", "ingest")
    builder.add_edge("ingest", "extract")
    builder.add_edge("extract", "validate")
    builder.add_edge("validate", "match")
    builder.add_edge("match", "audit")
    builder.add_edge("audit", "evidence")
    builder.add_edge("evidence", "draft")
    builder.add_edge("draft", "approval")
    builder.add_edge("approval", "send")
    builder.add_edge("send", "status")
    builder.add_edge("status", END)
    builder.add_edge("error", END)

    return builder.compile(checkpointer=checkpointer)


def run_workflow(graph, deps, client_id, invoice_id, user_id=None, thread_id=None):
    """Run the workflow from the beginning (or resume from checkpoint).

    Returns the final state.
    """
    import uuid

    initial_state = WorkflowState(
        client_id=client_id,
        invoice_id=invoice_id,
        user_id=user_id,
        workflow_run_id=uuid.uuid4(),
        file_upload_id=None,
    )

    config = {"configurable": {"thread_id": thread_id or str(initial_state.workflow_run_id)}}

    result = graph.invoke(initial_state, config=config)
    return result


def resume_workflow(graph, deps, thread_id, user_id, action, notes=None,
                    edited_subject=None, edited_body=None):
    """Resume a paused workflow after human approval.

    Sends a Command(resume=...) to the LangGraph checkpointer.
    """
    from langgraph.types import Command

    resume_data = {
        "action": action,
        "notes": notes or "",
        "edited_subject": edited_subject,
        "edited_body": edited_body,
    }

    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(Command(resume=resume_data), config=config)
    return result
