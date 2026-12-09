"""Audit engine — orchestrates all rules over a single invoice.

Pure Python.  No database or network calls inside rule functions.  The engine
takes structured data (confirmed contract rules, invoice with lines, shipment
records) and returns findings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from app.audit.matching import is_ambiguous_match, match_line_to_shipment
from app.audit.models import (
    ContractRule,
    Finding,
    Invoice,
    InvoiceLine,
    ShipmentRecord,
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

# Default tolerance: one minor currency unit (e.g. $0.01).  Rounding
# differences of one minor unit are acceptable and not flagged.
DEFAULT_TOLERANCE = Decimal("0.01")


@dataclass
class AuditContext:
    """All data a rule needs to evaluate a single invoice line."""

    contract: ContractRule
    shipment: Optional[ShipmentRecord]
    invoice: Invoice
    invoice_line: InvoiceLine
    all_invoices: list[Invoice]
    all_shipments: list[ShipmentRecord]
    tolerance: Decimal = DEFAULT_TOLERANCE


class AuditEngine:
    """Runs every audit rule over every line of every invoice."""

    def __init__(self, tolerance: Decimal = DEFAULT_TOLERANCE):
        self.tolerance = tolerance
        # Per-line rules (run once per invoice line)
        self.line_rules = [
            WrongRateRule(),
            WrongWeightRule(),
            SurchargeRule(),
            ExpiredRateRule(),
            ArithmeticErrorRule(),
            ShipmentNotFoundRule(),
            AmbiguousMatchRule(),
        ]
        # Cross-invoice rule (run once per unique shipment)
        self.duplicate_rule = DuplicateBillingRule()

    def audit_invoice(
        self,
        contract: ContractRule,
        invoice: Invoice,
        shipments: list[ShipmentRecord],
        all_invoices: list[Invoice],
    ) -> list[Finding]:
        """Audit a single invoice against a contract and shipment records.

        Returns a list of Finding objects.  A fully valid invoice produces an
        empty list (zero findings).
        """
        findings: list[Finding] = []

        # Build a lookup of shipments by id for matching.
        shipment_by_id = {s.shipment_id: s for s in shipments}

        for line in invoice.line_items:
            shipment = match_line_to_shipment(line, shipments)

            # Ambiguous match check (multiple shipments share reference)
            if line.shipment_reference and not is_ambiguous_match(line, shipments) and shipment is None:
                # Reference exists but no unique match — handled by ShipmentNotFound
                pass

            ctx = AuditContext(
                contract=contract,
                shipment=shipment,
                invoice=invoice,
                invoice_line=line,
                all_invoices=all_invoices,
                all_shipments=shipments,
                tolerance=self.tolerance,
            )

            for rule in self.line_rules:
                findings.extend(rule.check(ctx))

        # Cross-invoice duplicate billing: run once per unique shipment
        # referenced in this invoice.
        seen_shipment_refs: set[str] = set()
        for line in invoice.line_items:
            if line.shipment_reference and line.shipment_reference not in seen_shipment_refs:
                seen_shipment_refs.add(line.shipment_reference)
                ctx = AuditContext(
                    contract=contract,
                    shipment=shipment_by_id.get(line.shipment_reference),
                    invoice=invoice,
                    invoice_line=line,
                    all_invoices=all_invoices,
                    all_shipments=shipments,
                    tolerance=self.tolerance,
                )
                findings.extend(self.duplicate_rule.check(ctx))

        return findings

    def audit_all(
        self,
        contracts: dict[str, ContractRule],
        invoices: list[Invoice],
        shipments: list[ShipmentRecord],
    ) -> dict[str, list[Finding]]:
        """Audit every invoice.  Returns {invoice_id: [findings]}."""
        results: dict[str, list[Finding]] = {}
        for invoice in invoices:
            contract = contracts.get(invoice.contract_id)
            if contract is None:
                # No contract for this invoice — skip rate-based rules but
                # still run structural checks?  We cannot validate without a
                # contract, so produce no findings here.
                results[invoice.invoice_id] = []
                continue
            results[invoice.invoice_id] = self.audit_invoice(
                contract, invoice, shipments, invoices
            )
        return results


def audit_invoice(
    contract: ContractRule,
    invoice: Invoice,
    shipments: list[ShipmentRecord],
    all_invoices: list[Invoice] | None = None,
    tolerance: Decimal = DEFAULT_TOLERANCE,
) -> list[Finding]:
    """Convenience function: audit a single invoice.

    If ``all_invoices`` is omitted, duplicate-billing across invoices is not
    checked (only within-invoice structure).
    """
    if all_invoices is None:
        all_invoices = [invoice]
    engine = AuditEngine(tolerance=tolerance)
    return engine.audit_invoice(contract, invoice, shipments, all_invoices)
