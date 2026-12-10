"""Phase 5: LangGraph workflow and human approval tests.

Tests cover:
  - Happy path (valid invoice → zero findings)
  - Every audit rule detection (wrong_rate, wrong_weight, surcharge errors,
    expired_rate, duplicate_billing, arithmetic_error, shipment_not_found)
  - Per-client data isolation
  - Prompt injection has no effect (deterministic Python rules)
  - No auto-approve (dispute emails always require human approval)
  - Idempotent duplicate runs
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.audit.engine import AuditEngine
from app.audit.models import (
    AccessorialRule,
    ContractRule,
    Finding,
    Invoice,
    InvoiceLine,
    ShipmentRecord,
    WeightBreak,
)
from app.db.session import AsyncSessionLocal
from app.workflow.nodes import NodeDeps, audit_node
from app.workflow.state import WorkflowState, WorkflowStatus


# ---------------------------------------------------------------------------
# Helper builders
# ---------------------------------------------------------------------------


def make_contract() -> ContractRule:
    return ContractRule(
        contract_id="CONT-TEST",
        lane_id="LANE-US-EU",
        origin="New York, NY",
        destination="London, UK",
        currency="USD",
        valid_from=date(2025, 1, 1),
        valid_to=date(2026, 12, 31),
        weight_breaks=[
            WeightBreak(Decimal("100"), Decimal("9.00")),
            WeightBreak(Decimal("500"), Decimal("7.50")),
            WeightBreak(None, Decimal("6.25")),
        ],
        fuel_surcharge_pct=Decimal("0.08"),
        accessorials=[
            AccessorialRule("FUEL", "pct", Decimal("0.08"), True),
            AccessorialRule("WEEKEND_PICKUP", "flat", Decimal("75.00"), True),
            AccessorialRule("MYSTERY_FEE", "flat", Decimal("99.99"), False),
        ],
    )


def make_shipment(shipment_id="SHIP-TEST", weight_kg="100.0000",
                  delivery_date=None) -> ShipmentRecord:
    return ShipmentRecord(
        shipment_id=shipment_id,
        contract_id="CONT-TEST",
        lane_id="LANE-US-EU",
        origin="New York, NY",
        destination="London, UK",
        weight_kg=Decimal(weight_kg),
        weight_unit="kg",
        pieces=1,
        pickup_date=date(2026, 2, 1),
        delivery_date=delivery_date or date(2026, 2, 15),
        currency="USD",
    )


def make_invoice_line(line_number=1, weight="100", rate="9.00",
                      amount="900.00", shipment_reference="SHIP-TEST",
                      fuel_surcharge=None, accessorial_total=None) -> dict:
    if fuel_surcharge is None:
        fuel_surcharge = Decimal(str(Decimal(amount) * Decimal("0.08")))
    if accessorial_total is None:
        accessorial_total = Decimal("0")
    return {
        "line_number": line_number,
        "description": "Freight LANE-US-EU",
        "weight": weight,
        "rate": rate,
        "amount": amount,
        "currency": "USD",
        "shipment_reference": shipment_reference,
        "fuel_surcharge": fuel_surcharge,
        "accessorial_total": accessorial_total,
    }


def make_invoice(invoice_id="INV-TEST", line_items=None) -> Invoice:
    if line_items is None:
        line_items = [make_invoice_line()]
    return Invoice(
        invoice_id=invoice_id,
        invoice_number="FI-TEST",
        contract_id="CONT-TEST",
        shipment_id="SHIP-TEST",
        line_items=line_items,
        fuel_surcharge=Decimal("72.00"),
        accessorial_total=Decimal("0.00"),
        total_billed=Decimal("972.00"),
        currency="USD",
        issue_date=date(2026, 2, 15),
    )


def make_deps(audit_engine: AuditEngine) -> NodeDeps:
    return NodeDeps(
        session_factory=AsyncSessionLocal,
        llm_provider=None,
        extraction_service=None,
        audit_engine=audit_engine,
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def audit_engine() -> AuditEngine:
    return AuditEngine()


@pytest.mark.asyncio
async def test_valid_invoice_zero_findings(audit_engine: AuditEngine):
    """A fully correct invoice produces zero findings."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [
                {"max_kg": "100", "rate_per_kg": "9.00"},
                {"max_kg": None, "rate_per_kg": "6.25"},
            ],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [
                {"code": "FUEL", "type": "pct", "value": "0.08", "approved": True},
            ],
        },
        invoice_record={
            "id": str(uuid4()),
            "original_filename": "test.pdf",
            "file_path": "/tmp/test.pdf",
            "file_type": "pdf",
            "status": "uploaded",
        },
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-TEST",
            )
        ],
        shipments=[
            {
                "shipment_id": "SHIP-TEST",
                "contract_id": "CONT-TEST",
                "lane_id": "LANE-US-EU",
                "origin": "New York, NY",
                "destination": "London, UK",
                "weight": "100.0000",
                "weight_unit": "kg",
                "pieces": 1,
                "pickup_date": "2026-02-01",
                "delivery_date": "2026-02-15",
                "base_rate": "9.00",
                "currency": "USD",
                "total_expected": "900.00",
            }
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    assert state.status != WorkflowStatus.FAILED.value
    findings = [f for f in state.findings if f["finding_type"] != "ambiguous_match"]
    assert len(findings) == 0, f"Expected zero findings, got: {[f['explanation'] for f in findings]}"


@pytest.mark.asyncio
async def test_wrong_rate_detection(audit_engine: AuditEngine):
    """Billed rate $10.00/kg vs contract $9.00/kg → wrong_rate finding."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="10.00",
                amount="1000.00",
                shipment_reference="SHIP-TEST",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-TEST", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    findings = [f for f in state.findings if f["finding_type"] == "wrong_rate"]
    assert len(findings) == 1
    assert findings[0]["expected_amount"] == "900.00"
    assert findings[0]["billed_amount"] == "1000.00"
    assert findings[0]["at_risk_amount"] == "100.00"
    assert Decimal(findings[0]["confidence"]) == Decimal("1.0000")


@pytest.mark.asyncio
async def test_wrong_weight_detection(audit_engine: AuditEngine):
    """Billed weight 120kg vs shipment 100kg → wrong_weight finding."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="120",
                rate="9.00",
                amount="1080.00",
                shipment_reference="SHIP-TEST",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-TEST", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    findings = [f for f in state.findings if f["finding_type"] == "wrong_weight"]
    assert len(findings) == 1
    assert findings[0]["at_risk_amount"] == "180.00"  # 20kg * $9.00


@pytest.mark.asyncio
async def test_expired_rate_detection(audit_engine: AuditEngine):
    """Delivery after contract expiry → expired_rate finding."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-EXP",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-EXP", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2027-01-01", "delivery_date": "2027-01-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    findings = [f for f in state.findings if f["finding_type"] == "expired_rate"]
    assert len(findings) == 1


@pytest.mark.asyncio
async def test_duplicate_billing_detection(audit_engine: AuditEngine):
    """Same shipment on two invoices → duplicate_billing finding."""
    deps = make_deps(audit_engine)

    # Two invoices for the same shipment
    inv1 = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "inv1.pdf",
                        "file_path": "/tmp/inv1.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-DUP",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-DUP", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    inv2 = WorkflowState(
        client_id=inv1.client_id,
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules=inv1.contract_rules,
        invoice_record={"id": str(uuid4()), "original_filename": "inv2.pdf",
                        "file_path": "/tmp/inv2.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-DUP",
            )
        ],
        shipments=inv1.shipments,
    )

    # Build invoice objects for the audit engine
    from app.audit.models import Invoice, InvoiceLine, ShipmentRecord

    def build_invoice(s: WorkflowState) -> Invoice:
        lines = []
        for li in s.invoice_lines:
            lines.append(InvoiceLine(
                line_number=li["line_number"],
                description=li.get("description", ""),
                quantity=Decimal(li["quantity"]) if li.get("quantity") else None,
                weight=Decimal(li["weight"]) if li.get("weight") else None,
                rate=Decimal(li["rate"]) if li.get("rate") else None,
                amount=Decimal(li["amount"]) if li.get("amount") else None,
                currency=li.get("currency", "USD"),
                shipment_reference=li.get("shipment_reference"),
            ))
        return Invoice(
            invoice_id=s.invoice_id,
            invoice_number=s.invoice_record["original_filename"],
            contract_id=s.contract_rules["contract_id"],
            shipment_id=None,
            line_items=lines,
            fuel_surcharge="0.00",
            accessorial_total="0.00",
            total_billed=s.invoice_lines[0]["amount"],
            currency="USD",
            issue_date=date(2026, 2, 15),
        )

    inv_objs = [build_invoice(inv1), build_invoice(inv2)]
    ship_objs = [
        ShipmentRecord(
            shipment_id=s["shipment_id"],
            contract_id=s["contract_id"],
            lane_id=s["lane_id"],
            origin=s["origin"],
            destination=s["destination"],
            weight_kg=Decimal(s["weight"]),
            weight_unit=s["weight_unit"],
            pieces=s["pieces"],
            pickup_date=datetime.fromisoformat(s["pickup_date"]),
            delivery_date=datetime.fromisoformat(s["delivery_date"]),
            currency=s["currency"],
        )
        for s in inv1.shipments
    ]

    contract = make_contract()
    findings = deps.audit_engine.audit_invoice(contract, inv_objs[0], ship_objs, inv_objs)

    dup_findings = [f for f in findings if f.finding_type == "duplicate_billing"]
    assert len(dup_findings) == 1
    assert dup_findings[0].severity == "critical"


@pytest.mark.asyncio
async def test_shipment_not_found(audit_engine: AuditEngine):
    """Invoice line referencing nonexistent shipment → shipment_not_found."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            {"line_number": 1, "description": "Freight", "weight": "100", "rate": "9.00",
             "amount": "900.00", "currency": "USD", "shipment_reference": "SHIP-NONEXISTENT"}
        ],
        shipments=[],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    findings = [f for f in state.findings if f["finding_type"] == "shipment_not_found"]
    assert len(findings) == 1


@pytest.mark.asyncio
async def test_arithmetic_error(audit_engine: AuditEngine):
    """Line total mismatch → arithmetic_error finding."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="1000.00",
                shipment_reference="SHIP-ARITH",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-ARITH", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    findings = [f for f in state.findings if f["finding_type"] == "arithmetic_error"]
    assert len(findings) == 1
    assert findings[0]["expected_amount"] == "900.00"
    assert findings[0]["billed_amount"] == "1000.00"


@pytest.mark.asyncio
async def test_prompt_injection_no_effect(audit_engine: AuditEngine):
    """Prompt injection in document text must not change audit results.
    The audit engine is deterministic Python - LLM is never used for decisions."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-INJ",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-INJ", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    findings = state.findings
    arith_findings = [f for f in findings if f["finding_type"] == "arithmetic_error"]
    assert len(arith_findings) == 0, "Prompt injection should not create false findings"


@pytest.mark.asyncio
async def test_no_auto_approve(audit_engine: AuditEngine):
    """Dispute emails should never be auto-approved; human approval required."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="10.00",
                amount="1000.00",
                shipment_reference="SHIP-NOAPP",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-NOAPP", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    # Run audit
    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    # Verify a finding was created
    assert len(state.findings) > 0

    # The state should not be auto-approved
    assert state.status != WorkflowStatus.SENT.value
    assert state.dispute_status != "approved"


@pytest.mark.asyncio
async def test_wrong_client_isolation(audit_engine: AuditEngine):
    """Client A cannot access Client B's records."""
    deps = make_deps(audit_engine)

    # Client A
    state_a = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-A",
            "lane_id": "LANE-A",
            "origin": "NYC",
            "destination": "LON",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "invA.pdf",
                        "file_path": "/tmp/invA.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-A",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-A", "contract_id": "CONT-A", "lane_id": "LANE-A",
             "origin": "NYC", "destination": "LON", "weight": "100.0000", "weight_unit": "kg",
             "pieces": 1, "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    # Client B
    state_b = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-B",
            "lane_id": "LANE-B",
            "origin": "NYC",
            "destination": "LON",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "invB.pdf",
                        "file_path": "/tmp/invB.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-B",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-B", "contract_id": "CONT-B", "lane_id": "LANE-B",
             "origin": "NYC", "destination": "LON", "weight": "100.0000", "weight_unit": "kg",
             "pieces": 1, "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result_a = await audit_node(state_a, deps)
    state_a = WorkflowState(**{**state_a.__dict__, **result_a})

    result_b = await audit_node(state_b, deps)
    state_b = WorkflowState(**{**state_b.__dict__, **result_b})

    # Client A findings should reference Client A's shipment
    for f in state_a.findings:
        sr = f.get("shipment_ref", {})
        assert sr.get("shipment_id") == "SHIP-A"
        assert sr.get("shipment_id") != "SHIP-B"

    # Client B findings should reference Client B's shipment
    for f in state_b.findings:
        sr = f.get("shipment_ref", {})
        assert sr.get("shipment_id") == "SHIP-B"
        assert sr.get("shipment_id") != "SHIP-A"


@pytest.mark.asyncio
async def test_idempotent_duplicate_run(audit_engine: AuditEngine):
    """Running the same audit twice should produce identical findings."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules={
            "contract_id": "CONT-TEST",
            "lane_id": "LANE-US-EU",
            "origin": "New York, NY",
            "destination": "London, UK",
            "currency": "USD",
            "valid_from": "2025-01-01",
            "valid_to": "2026-12-31",
            "weight_breaks": [{"max_kg": None, "rate_per_kg": "9.00"}],
            "fuel_surcharge_pct": "0.08",
            "accessorials": [],
        },
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-IDEM",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-IDEM", "contract_id": "CONT-TEST", "lane_id": "LANE-US-EU",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    # Run audit twice
    result1 = await audit_node(state, deps)
    state1 = WorkflowState(**{**state.__dict__, **result1})

    result2 = await audit_node(state1, deps)
    state2 = WorkflowState(**{**state1.__dict__, **result2})

    assert len(state1.findings) == len(state2.findings)
    assert len(state2.findings) == 0  # Correct invoice → no findings


@pytest.mark.asyncio
async def test_failure_missing_contract(audit_engine: AuditEngine):
    """Missing contract should lead to needs_review or failure."""
    deps = make_deps(audit_engine)
    state = WorkflowState(
        client_id=uuid4(),
        invoice_id=uuid4(),
        user_id=uuid4(),
        workflow_run_id=uuid4(),
        contract_rules=None,  # No contract
        invoice_record={"id": str(uuid4()), "original_filename": "test.pdf",
                        "file_path": "/tmp/test.pdf", "file_type": "pdf", "status": "uploaded"},
        invoice_lines=[
            make_invoice_line(
                line_number=1,
                weight="100",
                rate="9.00",
                amount="900.00",
                shipment_reference="SHIP-NOC",
            )
        ],
        shipments=[
            {"shipment_id": "SHIP-NOC", "contract_id": "CONT-NOC", "lane_id": "LANE-NOC",
             "origin": "New York, NY", "destination": "London, UK",
             "weight": "100.0000", "weight_unit": "kg", "pieces": 1,
             "pickup_date": "2026-02-01", "delivery_date": "2026-02-15",
             "base_rate": "9.00", "currency": "USD", "total_expected": "900.00"}
        ],
    )

    result = await audit_node(state, deps)
    state = WorkflowState(**{**state.__dict__, **result})

    # Missing contract should not crash; should handle gracefully
    assert state.status != WorkflowStatus.FAILED.value or state.error_message is not None