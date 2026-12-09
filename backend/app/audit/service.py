"""Audit service layer.

Loads structured data and saves findings.  The rule functions themselves are
pure (no database or network), but this layer bridges to persistence and to
the LangGraph workflow (human approval gates).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from app.audit.engine import AuditEngine, AuditContext, audit_invoice
from app.audit.models import (
    AccessorialRule,
    ContractRule,
    Finding,
    Invoice,
    InvoiceLine,
    ShipmentRecord,
    WeightBreak,
    money,
)


class AuditService:
    """Coordinates loading data, running the engine, and saving findings."""

    def __init__(self, tolerance: Decimal = Decimal("0.01")):
        self.engine = AuditEngine(tolerance=tolerance)

    def audit_invoice(
        self,
        contract: ContractRule,
        invoice: Invoice,
        shipments: list[ShipmentRecord],
        all_invoices: list[Invoice],
    ) -> list[Finding]:
        """Run all rules over one invoice and return findings.

        This is the entry point used by the LangGraph workflow.  The workflow
        then presents findings to a human for approval before any dispute
        email is drafted.
        """
        return self.engine.audit_invoice(contract, invoice, shipments, all_invoices)

    def audit_all(
        self,
        contracts: dict[str, ContractRule],
        invoices: list[Invoice],
        shipments: list[ShipmentRecord],
    ) -> dict[str, list[Finding]]:
        """Audit every invoice.  Returns {invoice_id: [findings]}."""
        return self.engine.audit_all(contracts, invoices, shipments)

    # ------------------------------------------------------------------
    # Helpers for building structured records from raw data (tests, scripts)
    # ------------------------------------------------------------------

    @staticmethod
    def build_contract(
        contract_id: str,
        lane_id: str,
        origin: str,
        destination: str,
        currency: str,
        valid_from: date,
        valid_to: date,
        weight_breaks: list[tuple[str | None, str]],
        fuel_surcharge_pct: str,
        accessorials: list[tuple[str, str, str, bool]],
    ) -> ContractRule:
        """Build a ContractRule from plain values (useful in tests/scripts).

        ``weight_breaks`` is a list of (max_kg_or_None, rate_per_kg).
        ``accessorials`` is a list of (code, type, value, approved).
        """
        breaks = [
            WeightBreak(
                None if mx is None else Decimal(mx),
                Decimal(rate),
            )
            for mx, rate in weight_breaks
        ]
        accs = [
            AccessorialRule(code, typ, Decimal(val), approved)
            for code, typ, val, approved in accessorials
        ]
        return ContractRule(
            contract_id=contract_id,
            lane_id=lane_id,
            origin=origin,
            destination=destination,
            currency=currency,
            valid_from=valid_from,
            valid_to=valid_to,
            weight_breaks=breaks,
            fuel_surcharge_pct=Decimal(fuel_surcharge_pct),
            accessorials=accs,
        )

    @staticmethod
    def build_shipment(
        shipment_id: str,
        contract_id: str,
        lane_id: str,
        origin: str,
        destination: str,
        weight_kg: str,
        weight_unit: str,
        pieces: int,
        pickup_date: date,
        delivery_date: date,
        currency: str,
    ) -> ShipmentRecord:
        return ShipmentRecord(
            shipment_id=shipment_id,
            contract_id=contract_id,
            lane_id=lane_id,
            origin=origin,
            destination=destination,
            weight_kg=Decimal(weight_kg),
            weight_unit=weight_unit,
            pieces=pieces,
            pickup_date=pickup_date,
            delivery_date=delivery_date,
            currency=currency,
        )

    @staticmethod
    def build_invoice_line(
        line_number: int,
        description: str,
        quantity: str | None,
        weight: str | None,
        rate: str | None,
        amount: str | None,
        currency: str,
        shipment_reference: str | None = None,
    ) -> InvoiceLine:
        return InvoiceLine(
            line_number=line_number,
            description=description,
            quantity=Decimal(quantity) if quantity is not None else None,
            weight=Decimal(weight) if weight is not None else None,
            rate=Decimal(rate) if rate is not None else None,
            amount=Decimal(amount) if amount is not None else None,
            currency=currency,
            shipment_reference=shipment_reference,
        )

    @staticmethod
    def build_invoice(
        invoice_id: str,
        invoice_number: str,
        contract_id: str,
        shipment_id: str | None,
        line_items: list[InvoiceLine],
        fuel_surcharge: str,
        accessorial_total: str,
        total_billed: str,
        currency: str,
        issue_date: date,
    ) -> Invoice:
        return Invoice(
            invoice_id=invoice_id,
            invoice_number=invoice_number,
            contract_id=contract_id,
            shipment_id=shipment_id,
            line_items=line_items,
            fuel_surcharge=Decimal(fuel_surcharge),
            accessorial_total=Decimal(accessorial_total),
            total_billed=Decimal(total_billed),
            currency=currency,
            issue_date=issue_date,
        )
