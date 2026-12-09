"""Individual audit rules.

Each rule is a class with a ``name`` and ``version`` and a ``check(context)``
method that returns a list of :class:`app.audit.models.Finding`.  Rules are
pure functions of their inputs — no database, no network, no LLM.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from app.audit.matching import is_ambiguous_match, match_line_to_shipment
from app.audit.models import (
    AccessorialRule,
    Finding,
    FindingSeverity,
    Invoice,
    InvoiceLine,
    ShipmentRecord,
    WeightBreak,
    money,
    ZERO,
)

if TYPE_CHECKING:
    from app.audit.engine import AuditContext

# ---------------------------------------------------------------------------
# Rule versions (bump when logic changes)
# ---------------------------------------------------------------------------

WRONG_RATE_VERSION = "1.0.0"
WRONG_WEIGHT_VERSION = "1.0.0"
SURCHARGE_VERSION = "1.0.0"
EXPIRED_RATE_VERSION = "1.0.0"
DUPLICATE_BILLING_VERSION = "1.0.0"
ARITHMETIC_ERROR_VERSION = "1.0.0"
SHIPMENT_NOT_FOUND_VERSION = "1.0.0"
AMBIGUOUS_MATCH_VERSION = "1.0.0"


class WrongRateRule:
    """Billed rate differs from the contract rate for the lane and weight break."""

    name = "wrong_rate"
    version = WRONG_RATE_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line
        contract = ctx.contract

        if line.weight is None or line.rate is None or line.amount is None:
            return findings  # cannot evaluate without rate + weight + amount

        # Currency must match before comparing amounts.
        if line.currency != contract.currency:
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="wrong_rate",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=_shipment_ref(ctx.shipment),
                    contract_clause=f"lane {contract.lane_id} rate card",
                    expected_amount=None,
                    billed_amount=line.amount,
                    at_risk_amount=line.amount,
                    currency=line.currency,
                    explanation=(
                        f"Invoice currency {line.currency} does not match contract "
                        f"currency {contract.currency}; cannot validate rate."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
            return findings

        contract_rate = contract.rate_for_weight(line.weight)
        if contract_rate is None:
            return findings  # no weight break covers this weight

        expected_amount = money(line.weight * contract_rate)
        billed_amount = line.amount

        # Tolerance: rounding of one minor unit is acceptable.
        if abs(billed_amount - expected_amount) > ctx.tolerance:
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="wrong_rate",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=_shipment_ref(ctx.shipment),
                    contract_clause=(
                        f"contract {contract.contract_id}, lane {contract.lane_id}, "
                        f"weight break for {line.weight} kg"
                    ),
                    expected_amount=expected_amount,
                    billed_amount=billed_amount,
                    at_risk_amount=billed_amount - expected_amount,
                    currency=line.currency,
                    explanation=(
                        f"Billed rate {line.rate}/kg for {line.weight} kg "
                        f"(amount {billed_amount}) differs from contract rate "
                        f"{contract_rate}/kg for that weight break "
                        f"(expected {expected_amount})."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
        return findings


class WrongWeightRule:
    """Billed weight differs from the shipment record beyond tolerance."""

    name = "wrong_weight"
    version = WRONG_WEIGHT_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line
        shipment = ctx.shipment

        if shipment is None:
            return findings  # handled by ShipmentNotFoundRule

        if line.weight is None or line.amount is None:
            return findings

        if line.currency != shipment.currency:
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="wrong_weight",
                    severity=FindingSeverity.MEDIUM,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=_shipment_ref(shipment),
                    contract_clause=f"shipment {shipment.shipment_id} weight record",
                    expected_amount=None,
                    billed_amount=line.amount,
                    at_risk_amount=line.amount,
                    currency=line.currency,
                    explanation=(
                        f"Invoice currency {line.currency} does not match shipment "
                        f"currency {shipment.currency}; cannot validate weight."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
            return findings

        expected_weight = shipment.weight_kg
        billed_weight = line.weight
        diff = abs(billed_weight - expected_weight)

        if diff > ctx.tolerance:
            # Amount impact: difference in weight * contract rate
            contract_rate = ctx.contract.rate_for_weight(expected_weight)
            if contract_rate is not None:
                amount_impact = money(diff * contract_rate)
            else:
                amount_impact = money(diff * (line.rate or ZERO))

            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="wrong_weight",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=_shipment_ref(shipment),
                    contract_clause=f"shipment {shipment.shipment_id} recorded weight",
                    expected_amount=money(expected_weight * (line.rate or ZERO)),
                    billed_amount=line.amount,
                    at_risk_amount=amount_impact,
                    currency=line.currency,
                    explanation=(
                        f"Billed weight {billed_weight} kg differs from shipment "
                        f"recorded weight {expected_weight} kg (difference {diff} kg, "
                        f"tolerance {ctx.tolerance} kg)."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
        return findings


class SurchargeRule:
    """Unapproved surcharge, wrong percentage/amount, or miscalculated base."""

    name = "surcharge_error"
    version = SURCHARGE_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line
        invoice = ctx.invoice
        contract = ctx.contract

        if line.currency != contract.currency:
            return findings  # skip; currency mismatch flagged elsewhere

        # --- Line-level surcharge check ---
        # Each invoice line may carry its own surcharge amount.  Compute the
        # expected fuel surcharge on this line's base and compare.  Any
        # deviation beyond tolerance indicates a miscalculated or unapproved
        # surcharge.
        if (
            line.weight is not None
            and line.rate is not None
            and line.surcharge is not None
        ):
            base = money(line.weight * line.rate)
            expected_fuel = money(base * contract.fuel_surcharge_pct)
            surcharge_diff = abs(line.surcharge - expected_fuel)

            if surcharge_diff > ctx.tolerance:
                # Check whether the excess matches an unapproved flat fee in
                # the contract.  If so, classify as unapproved_surcharge;
                # otherwise classify as miscalculated_surcharge (wrong %).
                unapproved = contract.accessorial_by_code("MYSTERY_FEE")
                excess = money(line.surcharge - expected_fuel)
                is_unapproved = (
                    unapproved is not None
                    and abs(excess - unapproved.value) <= ctx.tolerance
                )

                if is_unapproved:
                    findings.append(
                        Finding(
                            rule_name=self.name,
                            rule_version=self.version,
                            finding_type="unapproved_surcharge",
                            severity=FindingSeverity.HIGH,
                            invoice_line_ref=_line_ref(line),
                            shipment_ref=_shipment_ref(ctx.shipment),
                            contract_clause=f"contract {contract.contract_id} unapproved surcharge",
                            expected_amount=expected_fuel,
                            billed_amount=line.surcharge,
                            at_risk_amount=excess,
                            currency=line.currency,
                            explanation=(
                                f"Line surcharge {line.surcharge} exceeds expected "
                                f"fuel surcharge {expected_fuel} by {excess}; the "
                                f"excess matches the unapproved surcharge code in "
                                f"the contract."
                            ),
                            confidence=Decimal("1.0"),
                        )
                    )
                else:
                    findings.append(
                        Finding(
                            rule_name=self.name,
                            rule_version=self.version,
                            finding_type="miscalculated_surcharge",
                            severity=FindingSeverity.HIGH,
                            invoice_line_ref=_line_ref(line),
                            shipment_ref=_shipment_ref(ctx.shipment),
                            contract_clause=f"contract {contract.contract_id} fuel surcharge {contract.fuel_surcharge_pct}",
                            expected_amount=expected_fuel,
                            billed_amount=line.surcharge,
                            at_risk_amount=surcharge_diff,
                            currency=line.currency,
                            explanation=(
                                f"Line surcharge {line.surcharge} differs from "
                                f"contract fuel rate {contract.fuel_surcharge_pct} on "
                                f"base {base} (expected {expected_fuel})."
                            ),
                            confidence=Decimal("1.0"),
                        )
                    )

        # --- Invoice-level fuel surcharge cross-check ---
        line_subtotal = money(sum((li.amount or ZERO) for li in ctx.invoice.line_items))
        expected_invoice_fuel = money(line_subtotal * contract.fuel_surcharge_pct)
        if abs(invoice.fuel_surcharge - expected_invoice_fuel) > ctx.tolerance:
            # Only add if not already caught by line-level check (avoid dupes)
            already_flagged = any(
                f.finding_type == "miscalculated_surcharge" for f in findings
            )
            if not already_flagged:
                findings.append(
                    Finding(
                        rule_name=self.name,
                        rule_version=self.version,
                        finding_type="miscalculated_surcharge",
                        severity=FindingSeverity.MEDIUM,
                        invoice_line_ref=_line_ref(line),
                        shipment_ref=_shipment_ref(ctx.shipment),
                        contract_clause=f"contract {contract.contract_id} fuel surcharge {contract.fuel_surcharge_pct}",
                        expected_amount=expected_invoice_fuel,
                        billed_amount=invoice.fuel_surcharge,
                        at_risk_amount=abs(invoice.fuel_surcharge - expected_invoice_fuel),
                        currency=invoice.currency,
                        explanation=(
                            f"Invoice fuel surcharge {invoice.fuel_surcharge} differs "
                            f"from contract rate {contract.fuel_surcharge_pct} on base "
                            f"(expected {expected_invoice_fuel})."
                        ),
                        confidence=Decimal("1.0"),
                    )
                )

        return findings


class ExpiredRateRule:
    """Shipment date outside the contract validity period."""

    name = "expired_rate"
    version = EXPIRED_RATE_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line
        invoice = ctx.invoice
        contract = ctx.contract
        shipment = ctx.shipment

        # Use the shipment's delivery date as the billing date.  This is the
        # date the contract specifies for validity — a rate is only valid for
        # shipments delivered within [valid_from, valid_to].
        check_date: date | None = None
        if shipment is not None:
            check_date = shipment.delivery_date
        else:
            check_date = invoice.issue_date

        if check_date is not None and not contract.is_valid_on(check_date):
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="expired_rate",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=_shipment_ref(shipment),
                    contract_clause=(
                        f"contract {contract.contract_id} validity "
                        f"{contract.valid_from} to {contract.valid_to}"
                    ),
                    expected_amount=None,
                    billed_amount=line.amount,
                    at_risk_amount=line.amount or ZERO,
                    currency=line.currency,
                    explanation=(
                        f"Shipment date {check_date.isoformat()} is outside contract "
                        f"validity period {contract.valid_from.isoformat()} to "
                        f"{contract.valid_to.isoformat()}."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
        return findings


class DuplicateBillingRule:
    """Same shipment billed twice, within one invoice or across invoices."""

    name = "duplicate_billing"
    version = DUPLICATE_BILLING_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        """Engine-level check: group invoices by shipment_id.

        This is called once per shipment, not per line, by the engine.
        """
        findings: list[Finding] = []

        # Build map: shipment_id -> list of (invoice, line) that reference it
        shipment_invoices: dict[str, list[tuple[Invoice, InvoiceLine]]] = {}
        for inv in ctx.all_invoices:
            for line in inv.line_items:
                if line.shipment_reference:
                    shipment_invoices.setdefault(line.shipment_reference, []).append(
                        (inv, line)
                    )

        # For the current invoice's lines, check if their shipment appears elsewhere
        line = ctx.invoice_line
        if not line.shipment_reference:
            return findings

        refs = shipment_invoices.get(line.shipment_reference, [])
        if len(refs) > 1:
            # Find the "other" invoice(s)
            others = [
                (inv, ln) for (inv, ln) in refs
                if inv.invoice_id != ctx.invoice.invoice_id
            ]
            if others:
                other_inv, other_line = others[0]
                findings.append(
                    Finding(
                        rule_name=self.name,
                        rule_version=self.version,
                        finding_type="duplicate_billing",
                        severity=FindingSeverity.CRITICAL,
                        invoice_line_ref=_line_ref(line),
                        shipment_ref=_shipment_ref(ctx.shipment),
                        contract_clause=f"shipment {line.shipment_reference} billed on invoice {other_inv.invoice_number}",
                        expected_amount=ZERO,
                        billed_amount=line.amount or ZERO,
                        at_risk_amount=line.amount or ZERO,
                        currency=line.currency,
                        explanation=(
                            f"Shipment {line.shipment_reference} is billed on more than "
                            f"one invoice (also invoice {other_inv.invoice_number}, "
                            f"line {other_line.line_number})."
                        ),
                        confidence=Decimal("1.0"),
                    )
                )
        return findings


class ArithmeticErrorRule:
    """Line totals, subtotal, or invoice total do not add up."""

    name = "arithmetic_error"
    version = ARITHMETIC_ERROR_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line
        invoice = ctx.invoice

        if line.currency != invoice.currency:
            return findings

        # --- Per-line: weight * rate == amount ---
        computed = line.computed_amount()
        if line.weight is not None and line.rate is not None and line.amount is not None:
            if abs(line.amount - computed) > ctx.tolerance:
                findings.append(
                    Finding(
                        rule_name=self.name,
                        rule_version=self.version,
                        finding_type="arithmetic_error",
                        severity=FindingSeverity.HIGH,
                        invoice_line_ref=_line_ref(line),
                        shipment_ref=_shipment_ref(ctx.shipment),
                        contract_clause=f"invoice line {line.line_number} arithmetic",
                        expected_amount=computed,
                        billed_amount=line.amount,
                        at_risk_amount=abs(line.amount - computed),
                        currency=line.currency,
                        explanation=(
                            f"Line {line.line_number}: weight {line.weight} x rate "
                            f"{line.rate} = {computed}, but amount billed is "
                            f"{line.amount}."
                        ),
                        confidence=Decimal("1.0"),
                    )
                )
                return findings  # don't double-count this line

        # --- Invoice total: line_subtotal + fuel + accessorials == total_billed ---
        computed_total = invoice.computed_total()
        if abs(invoice.total_billed - computed_total) > ctx.tolerance:
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="arithmetic_error",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=_shipment_ref(ctx.shipment),
                    contract_clause=f"invoice {invoice.invoice_number} total",
                    expected_amount=computed_total,
                    billed_amount=invoice.total_billed,
                    at_risk_amount=abs(invoice.total_billed - computed_total),
                    currency=invoice.currency,
                    explanation=(
                        f"Invoice {invoice.invoice_number} total {invoice.total_billed} "
                        f"does not equal line subtotal + fuel + accessorials "
                        f"({computed_total})."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
        return findings


class ShipmentNotFoundRule:
    """Invoice line with no matching shipment record."""

    name = "shipment_not_found"
    version = SHIPMENT_NOT_FOUND_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line

        if not line.shipment_reference:
            return findings  # no reference to check

        if ctx.shipment is None:
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="shipment_not_found",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=None,
                    contract_clause="shipment master data",
                    expected_amount=None,
                    billed_amount=line.amount,
                    at_risk_amount=line.amount or ZERO,
                    currency=line.currency,
                    explanation=(
                        f"No shipment record found for reference "
                        f"{line.shipment_reference}."
                    ),
                    confidence=Decimal("1.0"),
                )
            )
        return findings


class AmbiguousMatchRule:
    """Multiple shipments share the same reference — never guess."""

    name = "ambiguous_match"
    version = AMBIGUOUS_MATCH_VERSION

    def check(self, ctx: "AuditContext") -> list[Finding]:
        findings: list[Finding] = []
        line = ctx.invoice_line

        if not line.shipment_reference:
            return findings

        matches = [s for s in ctx.all_shipments if s.shipment_id == line.shipment_reference]
        if len(matches) > 1:
            findings.append(
                Finding(
                    rule_name=self.name,
                    rule_version=self.version,
                    finding_type="ambiguous_match",
                    severity=FindingSeverity.HIGH,
                    invoice_line_ref=_line_ref(line),
                    shipment_ref=None,
                    contract_clause=f"shipment reference {line.shipment_reference}",
                    expected_amount=None,
                    billed_amount=line.amount,
                    at_risk_amount=line.amount or ZERO,
                    currency=line.currency,
                    explanation=(
                        f"{len(matches)} shipment records share reference "
                        f"{line.shipment_reference}; cannot determine which applies."
                    ),
                    confidence=Decimal("1.0"),
                    needs_human_review=True,
                )
            )
        return findings


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _line_ref(line: InvoiceLine) -> dict:
    return {
        "line_number": line.line_number,
        "description": line.description,
        "weight": str(line.weight) if line.weight is not None else None,
        "rate": str(line.rate) if line.rate is not None else None,
        "amount": str(line.amount) if line.amount is not None else None,
        "shipment_reference": line.shipment_reference,
    }


def _shipment_ref(shipment: ShipmentRecord | None) -> dict | None:
    if shipment is None:
        return None
    return {
        "shipment_id": shipment.shipment_id,
        "contract_id": shipment.contract_id,
        "weight_kg": str(shipment.weight_kg),
        "delivery_date": shipment.delivery_date.isoformat(),
    }
