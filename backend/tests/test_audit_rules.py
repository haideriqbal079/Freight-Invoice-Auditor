"""Unit tests for the audit rules engine (Phase 3).

Tests every rule including boundary and rounding cases.  A valid invoice
must produce zero findings.  All money uses Decimal.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.audit.engine import AuditEngine, AuditContext, audit_invoice
from app.audit.models import (
    AccessorialRule,
    ContractRule,
    FindingSeverity,
    Invoice,
    InvoiceLine,
    ShipmentRecord,
    WeightBreak,
    money,
    ZERO,
)
from app.audit.rules import (
    AmbiguousMatchRule,
    ArithmeticErrorRule,
    DuplicateBillingRule,
    ExpiredRateRule,
    SurchargeRule,
    WrongRateRule,
    WrongWeightRule,
    ShipmentNotFoundRule,
)
from app.audit.service import AuditService


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

STANDARD_CONTRACT = ContractRule(
    contract_id="CONT-001",
    lane_id="LANE-US-EU",
    origin="New York, NY",
    destination="London, UK",
    currency="USD",
    valid_from=date(2025, 1, 1),
    valid_to=date(2026, 12, 31),
    weight_breaks=[
        WeightBreak(Decimal("100"), Decimal("9.00")),
        WeightBreak(Decimal("500"), Decimal("7.50")),
        WeightBreak(None, Decimal("6.25")),  # top tier: any weight above 500
    ],
    fuel_surcharge_pct=Decimal("0.08"),
    accessorials=[
        AccessorialRule("FUEL", "pct", Decimal("0.08"), True),
        AccessorialRule("WEEKEND_PICKUP", "flat", Decimal("75.00"), True),
        AccessorialRule("INSURANCE", "pct", Decimal("0.03"), True),
        AccessorialRule("HAZMAT", "flat", Decimal("150.00"), True),
        AccessorialRule("MYSTERY_FEE", "flat", Decimal("99.99"), False),
    ],
)


def _shipment(
    shipment_id="SHIP-0001",
    weight_kg="100.0000",
    delivery_date: date | None = None,
) -> ShipmentRecord:
    return ShipmentRecord(
        shipment_id=shipment_id,
        contract_id="CONT-001",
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


def _invoice_line(
    line_number=1,
    description="Freight LANE-US-EU",
    weight=None,
    rate=None,
    amount=None,
    currency="USD",
    shipment_reference="SHIP-0001",
) -> InvoiceLine:
    return InvoiceLine(
        line_number=line_number,
        description=description,
        quantity=None,
        weight=Decimal(weight) if weight is not None else None,
        rate=Decimal(rate) if rate is not None else None,
        amount=Decimal(amount) if amount is not None else None,
        currency=currency,
        shipment_reference=shipment_reference,
    )


def _invoice(
    invoice_id="INV-0001",
    invoice_number="FI-0001",
    line_items=None,
    fuel_surcharge="0.00",
    accessorial_total="0.00",
    total_billed="0.00",
    currency="USD",
    issue_date=None,
) -> Invoice:
    if line_items is None:
        line_items = []
    return Invoice(
        invoice_id=invoice_id,
        invoice_number=invoice_number,
        contract_id="CONT-001",
        shipment_id="SHIP-0001",
        line_items=line_items,
        fuel_surcharge=Decimal(fuel_surcharge),
        accessorial_total=Decimal(accessorial_total),
        total_billed=Decimal(total_billed),
        currency=currency,
        issue_date=issue_date or date(2026, 2, 15),
    )


_SENTINEL = object()


def _ctx(
    line=None,
    invoice=None,
    shipment=_SENTINEL,
    contract=None,
    all_invoices=None,
    all_shipments=None,
) -> AuditContext:
    if contract is None:
        contract = STANDARD_CONTRACT
    if shipment is _SENTINEL:
        shipment = _shipment()
    if invoice is None:
        invoice = _invoice(line_items=[line] if line else [])
    if all_invoices is None:
        all_invoices = [invoice]
    if all_shipments is None:
        all_shipments = [shipment] if shipment is not None else []
    return AuditContext(
        contract=contract,
        shipment=shipment,
        invoice=invoice,
        invoice_line=line or _invoice_line(),
        all_invoices=all_invoices,
        all_shipments=all_shipments,
    )


def _run_rule(rule, ctx) -> list:
    return rule.check(ctx)


# ---------------------------------------------------------------------------
# Wrong rate tests
# ---------------------------------------------------------------------------

def test_wrong_rate_billed_higher_than_contract():
    """100 kg at $9/kg contract, billed at $10/kg → wrong_rate."""
    line = _invoice_line(weight="100", rate="10.00", amount="1000.00")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert len(findings) == 1
    f = findings[0]
    assert f.finding_type == "wrong_rate"
    assert f.expected_amount == money(Decimal("100") * Decimal("9.00"))  # 900.00
    assert f.billed_amount == Decimal("1000.00")
    assert f.at_risk_amount == Decimal("100.00")
    assert f.confidence == Decimal("1.0")


def test_wrong_rate_correct_rate_no_finding():
    """100 kg at $9/kg contract, billed at $9/kg → no finding."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert findings == []


def test_wrong_rate_weight_break_boundary_100kg():
    """Exactly 100 kg uses the $9/kg tier (boundary inclusive)."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert findings == []


def test_wrong_rate_weight_break_500kg():
    """500 kg uses the $7.50 tier."""
    line = _invoice_line(weight="500", rate="7.50", amount="3750.00")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert findings == []


def test_wrong_rate_weight_break_above_500():
    """600 kg uses the $6.25 top tier."""
    line = _invoice_line(weight="600", rate="6.25", amount="3750.00")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert findings == []


def test_wrong_rate_rounding_tolerance_one_cent():
    """Difference of $0.01 is within tolerance → no finding."""
    # 100 kg * $9.00 = $900.00, billed $900.01 → diff $0.01, within tolerance
    line = _invoice_line(weight="100", rate="9.00", amount="900.01")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert findings == []


def test_wrong_rate_rounding_beyond_tolerance():
    """Difference of $0.02 is beyond tolerance → finding."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.02")
    ctx = _ctx(line=line)
    findings = _run_rule(WrongRateRule(), ctx)
    assert len(findings) == 1


# ---------------------------------------------------------------------------
# Wrong weight tests
# ---------------------------------------------------------------------------

def test_wrong_weight_billed_more_than_shipment():
    """Shipment 100 kg, billed 120 kg → wrong_weight."""
    shipment = _shipment(weight_kg="100.0000")
    line = _invoice_line(weight="120", rate="9.00", amount="1080.00")
    ctx = _ctx(line=line, shipment=shipment)
    findings = _run_rule(WrongWeightRule(), ctx)
    assert len(findings) == 1
    assert findings[0].finding_type == "wrong_weight"
    assert findings[0].at_risk_amount == money(Decimal("20") * Decimal("9.00"))  # 180.00


def test_wrong_weight_within_tolerance_no_finding():
    """Shipment 100 kg, billed 100.005 kg → within tolerance, no finding."""
    shipment = _shipment(weight_kg="100.0000")
    line = _invoice_line(weight="100.005", rate="9.00", amount="900.05")
    ctx = _ctx(line=line, shipment=shipment)
    findings = _run_rule(WrongWeightRule(), ctx)
    assert findings == []


def test_wrong_weight_zero_quantity():
    """Zero weight billed → flagged if beyond tolerance."""
    shipment = _shipment(weight_kg="100.0000")
    line = _invoice_line(weight="0", rate="9.00", amount="0.00")
    ctx = _ctx(line=line, shipment=shipment)
    findings = _run_rule(WrongWeightRule(), ctx)
    assert len(findings) == 1


# ---------------------------------------------------------------------------
# Surcharge tests
# ---------------------------------------------------------------------------

def test_surcharge_fuel_miscalculated():
    """Fuel surcharge billed at wrong % → miscalculated_surcharge."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="200.00",  # should be 8% of 900 = 72.00
        accessorial_total="0.00",
        total_billed="1100.00",
    )
    ctx = _ctx(line=line, invoice=invoice)
    findings = _run_rule(SurchargeRule(), ctx)
    fuel_findings = [f for f in findings if f.finding_type == "miscalculated_surcharge"]
    assert len(fuel_findings) == 1
    assert fuel_findings[0].expected_amount == money(Decimal("900.00") * Decimal("0.08"))  # 72.00
    assert fuel_findings[0].billed_amount == Decimal("200.00")


def test_surcharge_correct_fuel_no_finding():
    """Fuel surcharge correct at 8% → no miscalculated_surcharge finding."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="72.00",  # 8% of 900
        accessorial_total="0.00",
        total_billed="972.00",
    )
    ctx = _ctx(line=line, invoice=invoice)
    findings = _run_rule(SurchargeRule(), ctx)
    fuel_findings = [f for f in findings if f.finding_type == "miscalculated_surcharge"]
    assert fuel_findings == []


# ---------------------------------------------------------------------------
# Expired rate tests
# ---------------------------------------------------------------------------

def test_expired_rate_delivery_after_valid_to():
    """Delivery date after contract expiry → expired_rate."""
    shipment = _shipment(delivery_date=date(2027, 1, 15))  # after 2026-12-31
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(line_items=[line], issue_date=date(2027, 1, 15))
    ctx = _ctx(line=line, shipment=shipment, invoice=invoice)
    findings = _run_rule(ExpiredRateRule(), ctx)
    assert len(findings) == 1
    assert findings[0].finding_type == "expired_rate"


def test_expired_rate_delivery_before_valid_from():
    """Delivery date before contract start → expired_rate."""
    shipment = _shipment(delivery_date=date(2024, 6, 1))  # before 2025-01-01
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(line_items=[line], issue_date=date(2024, 6, 1))
    ctx = _ctx(line=line, shipment=shipment, invoice=invoice)
    findings = _run_rule(ExpiredRateRule(), ctx)
    assert len(findings) == 1


def test_expired_rate_within_validity_no_finding():
    """Delivery date within contract validity → no finding."""
    shipment = _shipment(delivery_date=date(2026, 6, 15))
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(line_items=[line], issue_date=date(2026, 6, 15))
    ctx = _ctx(line=line, shipment=shipment, invoice=invoice)
    findings = _run_rule(ExpiredRateRule(), ctx)
    assert findings == []


def test_expired_rate_on_last_valid_day_no_finding():
    """Delivery exactly on valid_to → valid (boundary inclusive)."""
    shipment = _shipment(delivery_date=date(2026, 12, 31))
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(line_items=[line], issue_date=date(2026, 12, 31))
    ctx = _ctx(line=line, shipment=shipment, invoice=invoice)
    findings = _run_rule(ExpiredRateRule(), ctx)
    assert findings == []


# ---------------------------------------------------------------------------
# Duplicate billing tests
# ---------------------------------------------------------------------------

def test_duplicate_billing_same_shipment_two_invoices():
    """Same shipment on two invoices → duplicate_billing."""
    inv1 = _invoice(invoice_id="INV-001", invoice_number="FI-001",
                    line_items=[_invoice_line(weight="100", rate="9.00", amount="900.00")])
    inv2 = _invoice(invoice_id="INV-002", invoice_number="FI-002",
                    line_items=[_invoice_line(weight="100", rate="9.00", amount="900.00")])
    ctx = _ctx(line=inv1.line_items[0], invoice=inv1, all_invoices=[inv1, inv2])
    findings = _run_rule(DuplicateBillingRule(), ctx)
    assert len(findings) == 1
    assert findings[0].finding_type == "duplicate_billing"
    assert findings[0].severity == FindingSeverity.CRITICAL


def test_duplicate_billing_single_invoice_no_finding():
    """Shipment on only one invoice → no duplicate finding."""
    inv1 = _invoice(invoice_id="INV-001", invoice_number="FI-001",
                    line_items=[_invoice_line(weight="100", rate="9.00", amount="900.00")])
    ctx = _ctx(line=inv1.line_items[0], invoice=inv1, all_invoices=[inv1])
    findings = _run_rule(DuplicateBillingRule(), ctx)
    assert findings == []


# ---------------------------------------------------------------------------
# Arithmetic error tests
# ---------------------------------------------------------------------------

def test_arithmetic_error_line_amount_mismatch():
    """weight * rate != amount → arithmetic_error."""
    # 100 kg * $9 = $900, but billed $1000
    line = _invoice_line(weight="100", rate="9.00", amount="1000.00")
    invoice = _invoice(line_items=[line], total_billed="1000.00")
    ctx = _ctx(line=line, invoice=invoice)
    findings = _run_rule(ArithmeticErrorRule(), ctx)
    arith_findings = [f for f in findings if f.finding_type == "arithmetic_error"]
    assert len(arith_findings) == 1
    assert arith_findings[0].expected_amount == Decimal("900.00")
    assert arith_findings[0].billed_amount == Decimal("1000.00")


def test_arithmetic_error_invoice_total_mismatch():
    """Line items don't sum to invoice total → arithmetic_error."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="72.00",
        accessorial_total="0.00",
        total_billed="2000.00",  # should be 972.00
    )
    ctx = _ctx(line=line, invoice=invoice)
    findings = _run_rule(ArithmeticErrorRule(), ctx)
    total_findings = [f for f in findings if f.finding_type == "arithmetic_error"
                      and "total" in f.contract_clause]
    assert len(total_findings) == 1


def test_arithmetic_correct_no_finding():
    """All math adds up → no arithmetic_error."""
    line = _invoice_line(weight="100", rate="9.00", amount="900.00")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="72.00",
        accessorial_total="0.00",
        total_billed="972.00",
    )
    ctx = _ctx(line=line, invoice=invoice)
    findings = _run_rule(ArithmeticErrorRule(), ctx)
    arith_findings = [f for f in findings if f.finding_type == "arithmetic_error"]
    assert arith_findings == []


# ---------------------------------------------------------------------------
# Shipment not found tests
# ---------------------------------------------------------------------------

def test_shipment_not_found():
    """Line references nonexistent shipment → shipment_not_found."""
    line = _invoice_line(shipment_reference="SHIP-9999")
    ctx = _ctx(line=line, shipment=None, all_shipments=[])
    findings = _run_rule(ShipmentNotFoundRule(), ctx)
    assert len(findings) == 1
    assert findings[0].finding_type == "shipment_not_found"


def test_shipment_found_no_finding():
    """Line references existing shipment → no finding."""
    shipment = _shipment()
    line = _invoice_line(shipment_reference="SHIP-0001")
    ctx = _ctx(line=line, shipment=shipment, all_shipments=[shipment])
    findings = _run_rule(ShipmentNotFoundRule(), ctx)
    assert findings == []


# ---------------------------------------------------------------------------
# Ambiguous match tests
# ---------------------------------------------------------------------------

def test_ambiguous_match_multiple_shipments_same_ref():
    """Two shipments with same ID → ambiguous_match, needs human review."""
    s1 = _shipment(shipment_id="SHIP-DUP")
    s2 = _shipment(shipment_id="SHIP-DUP")
    line = _invoice_line(shipment_reference="SHIP-DUP")
    ctx = _ctx(line=line, shipment=None, all_shipments=[s1, s2])
    findings = _run_rule(AmbiguousMatchRule(), ctx)
    assert len(findings) == 1
    assert findings[0].finding_type == "ambiguous_match"
    assert findings[0].needs_human_review is True


# ---------------------------------------------------------------------------
# Full engine: valid invoice → zero findings
# ---------------------------------------------------------------------------

def test_valid_invoice_zero_findings():
    """A fully correct invoice produces zero findings."""
    shipment = _shipment(weight_kg="100.0000")
    line = _invoice_line(weight="100", rate="9.00", amount="900.00", shipment_reference="SHIP-0001")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="72.00",
        accessorial_total="0.00",
        total_billed="972.00",
        issue_date=date(2026, 2, 15),
    )
    findings = audit_invoice(
        STANDARD_CONTRACT, invoice, [shipment], [invoice]
    )
    assert findings == [], f"Expected zero findings, got: {[f.explanation for f in findings]}"


def test_engine_audit_all_structure():
    """Engine.audit_all returns {invoice_id: [findings]}."""
    shipment = _shipment(weight_kg="100.0000")
    line = _invoice_line(weight="100", rate="9.00", amount="900.00", shipment_reference="SHIP-0001")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="72.00",
        accessorial_total="0.00",
        total_billed="972.00",
        issue_date=date(2026, 2, 15),
    )
    engine = AuditEngine()
    results = engine.audit_all(
        {"CONT-001": STANDARD_CONTRACT}, [invoice], [shipment]
    )
    assert "INV-0001" in results
    assert results["INV-0001"] == []


# ---------------------------------------------------------------------------
# Confidence is always 1.0 for deterministic rules
# ---------------------------------------------------------------------------

def test_all_findings_have_confidence_one():
    """Every deterministic finding has confidence 1.0."""
    shipment = _shipment(weight_kg="100.0000")
    line = _invoice_line(weight="100", rate="10.00", amount="1000.00", shipment_reference="SHIP-0001")
    invoice = _invoice(
        line_items=[line],
        fuel_surcharge="200.00",
        accessorial_total="0.00",
        total_billed="1200.00",
        issue_date=date(2027, 1, 15),  # expired
    )
    findings = audit_invoice(
        STANDARD_CONTRACT, invoice, [shipment], [invoice]
    )
    for f in findings:
        assert f.confidence == Decimal("1.0"), f"Finding {f.finding_type} has confidence {f.confidence}"
