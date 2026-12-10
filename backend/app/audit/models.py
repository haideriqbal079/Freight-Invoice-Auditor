"""Structured data models for the audit rules engine.

All money fields use ``decimal.Decimal``.  The engine is pure Python and does
not depend on SQLAlchemy or any database layer.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

# ---------------------------------------------------------------------------
# Money helpers
# ---------------------------------------------------------------------------

CENT = Decimal("0.01")
ZERO = Decimal("0")


def money(x) -> Decimal:
    """Quantize a value to 2 decimal places using ROUND_HALF_UP.

    This is the documented rounding rule for the engine: all currency values
    are rounded to the minor unit (cents) using banker's-independent
    ROUND_HALF_UP so results are deterministic across platforms.
    """
    return Decimal(str(x)).quantize(CENT)


# ---------------------------------------------------------------------------
# Contract model
# ---------------------------------------------------------------------------


class WeightBreak:
    """A single weight-break tier from a rate agreement."""

    def __init__(self, max_kg: Optional[Decimal], rate_per_kg: Decimal):
        # max_kg=None means "any weight above the previous tier" (top tier).
        self.max_kg = max_kg
        self.rate_per_kg = money(rate_per_kg)

    def applies_to(self, weight_kg: Decimal) -> bool:
        if self.max_kg is None:
            return True
        return weight_kg <= self.max_kg

    def __repr__(self) -> str:
        cap = "inf" if self.max_kg is None else str(self.max_kg)
        return f"WeightBreak(<= {cap} kg @ {self.rate_per_kg}/kg)"


class AccessorialRule:
    """An approved (or unapproved) surcharge from a rate agreement."""

    def __init__(self, code: str, type: str, value: Decimal, approved: bool):
        self.code = code
        self.type = type  # "flat" or "pct"
        self.value = money(value)
        self.approved = approved

    def __repr__(self) -> str:
        return f"AccessorialRule({self.code}, {self.type} {self.value}, approved={self.approved})"


class ContractRule:
    """Structured contract rules extracted from a rate agreement."""

    def __init__(
        self,
        contract_id: str,
        lane_id: str,
        origin: str,
        destination: str,
        currency: str,
        valid_from: date,
        valid_to: date,
        weight_breaks: list[WeightBreak],
        fuel_surcharge_pct: Decimal,
        accessorials: list[AccessorialRule],
    ):
        self.contract_id = contract_id
        self.lane_id = lane_id
        self.origin = origin
        self.destination = destination
        self.currency = currency
        self.valid_from = valid_from
        self.valid_to = valid_to
        self.weight_breaks = weight_breaks
        self.fuel_surcharge_pct = money(fuel_surcharge_pct)
        self.accessorials = accessorials

    def rate_for_weight(self, weight_kg: Decimal) -> Optional[Decimal]:
        """Return the contract rate-per-kg for the given weight.

        Tiers are evaluated in order; the first tier whose max_kg >= weight
        (or the top tier with max_kg=None) wins.  Weight exactly on a boundary
        uses that tier's rate.
        """
        for br in self.weight_breaks:
            if br.applies_to(weight_kg):
                return br.rate_per_kg
        return None

    def accessorial_by_code(self, code: str) -> Optional[AccessorialRule]:
        for ac in self.accessorials:
            if ac.code == code:
                return ac
        return None

    def is_valid_on(self, d: date) -> bool:
        from_date = self.valid_from
        to_date = self.valid_to
        check_date = d
        # Normalize datetime to date for consistent comparison
        if isinstance(from_date, datetime):
            from_date = from_date.date()
        if isinstance(to_date, datetime):
            to_date = to_date.date()
        if isinstance(check_date, datetime):
            check_date = check_date.date()
        return from_date <= check_date <= to_date


# ---------------------------------------------------------------------------
# Shipment model
# ---------------------------------------------------------------------------


class ShipmentRecord:
    """One shipment record from the client's shipment system."""

    def __init__(
        self,
        shipment_id: str,
        contract_id: str,
        lane_id: str,
        origin: str,
        destination: str,
        weight_kg: Decimal,
        weight_unit: str,
        pieces: int,
        pickup_date: date,
        delivery_date: date,
        currency: str,
    ):
        self.shipment_id = shipment_id
        self.contract_id = contract_id
        self.lane_id = lane_id
        self.origin = origin
        self.destination = destination
        self.weight_kg = money(weight_kg)
        self.weight_unit = weight_unit
        self.pieces = pieces
        self.pickup_date = pickup_date
        self.delivery_date = delivery_date
        self.currency = currency


# ---------------------------------------------------------------------------
# Invoice / line model
# ---------------------------------------------------------------------------


class InvoiceLine:
    """A single line on a freight invoice."""

    def __init__(
        self,
        line_number: int,
        description: str,
        quantity: Optional[Decimal],
        weight: Optional[Decimal],
        rate: Optional[Decimal],
        amount: Optional[Decimal],
        currency: str,
        shipment_reference: Optional[str] = None,
        surcharge: Optional[Decimal] = None,
    ):
        self.line_number = line_number
        self.description = description
        self.quantity = money(quantity) if quantity is not None else None
        self.weight = money(weight) if weight is not None else None
        self.rate = money(rate) if rate is not None else None
        self.amount = money(amount) if amount is not None else None
        self.surcharge = money(surcharge) if surcharge is not None else None
        self.currency = currency
        self.shipment_reference = shipment_reference

    def computed_amount(self) -> Optional[Decimal]:
        """weight * rate, quantized; None if either input is missing."""
        if self.weight is None or self.rate is None:
            return None
        return money(self.weight * self.rate)


class Invoice:
    """A structured freight invoice with line items."""

    def __init__(
        self,
        invoice_id: str,
        invoice_number: str,
        contract_id: str,
        shipment_id: Optional[str],
        line_items: list[InvoiceLine],
        fuel_surcharge: Decimal,
        accessorial_total: Decimal,
        total_billed: Decimal,
        currency: str,
        issue_date: date,
    ):
        self.invoice_id = invoice_id
        self.invoice_number = invoice_number
        self.contract_id = contract_id
        self.shipment_id = shipment_id
        self.line_items = line_items
        self.fuel_surcharge = money(fuel_surcharge)
        self.accessorial_total = money(accessorial_total)
        self.total_billed = money(total_billed)
        self.currency = currency
        self.issue_date = issue_date

    def line_subtotal(self) -> Decimal:
        return money(sum((li.amount or ZERO) for li in self.line_items))

    def computed_total(self) -> Decimal:
        return money(self.line_subtotal() + self.fuel_surcharge + self.accessorial_total)


# ---------------------------------------------------------------------------
# Finding model
# ---------------------------------------------------------------------------


class FindingSeverity:
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Finding:
    """A detected billing error with proof and amounts."""

    def __init__(
        self,
        rule_name: str,
        rule_version: str,
        finding_type: str,
        severity: str,
        invoice_line_ref: dict,
        shipment_ref: Optional[dict],
        contract_clause: str,
        expected_amount: Optional[Decimal],
        billed_amount: Optional[Decimal],
        at_risk_amount: Decimal,
        currency: str,
        explanation: str,
        confidence: Decimal,
        needs_human_review: bool = False,
    ):
        self.rule_name = rule_name
        self.rule_version = rule_version
        self.finding_type = finding_type
        self.severity = severity
        self.invoice_line_ref = invoice_line_ref
        self.shipment_ref = shipment_ref
        self.contract_clause = contract_clause
        self.expected_amount = money(expected_amount) if expected_amount is not None else None
        self.billed_amount = money(billed_amount) if billed_amount is not None else None
        self.at_risk_amount = money(at_risk_amount)
        self.currency = currency
        self.explanation = explanation
        self.confidence = money(confidence)
        self.needs_human_review = needs_human_review

    def to_dict(self) -> dict:
        return {
            "rule_name": self.rule_name,
            "rule_version": self.rule_version,
            "finding_type": self.finding_type,
            "severity": self.severity,
            "invoice_line_ref": self.invoice_line_ref,
            "shipment_ref": self.shipment_ref,
            "contract_clause": self.contract_clause,
            "expected_amount": str(self.expected_amount) if self.expected_amount is not None else None,
            "billed_amount": str(self.billed_amount) if self.billed_amount is not None else None,
            "at_risk_amount": str(self.at_risk_amount),
            "currency": self.currency,
            "explanation": self.explanation,
            "confidence": str(self.confidence),
            "needs_human_review": self.needs_human_review,
        }

    def __repr__(self) -> str:
        return (
            f"Finding({self.finding_type}, {self.severity}, "
            f"at_risk={self.at_risk_amount} {self.currency})"
        )
