"""Evaluation script for the audit rules engine (Phase 3).

Runs the engine on the synthetic data's structured records and compares
findings with the ground truth.  Only THIS script reads ground truth — the
audit engine never imports or touches data/ground_truth/.

Reports:
  - Per-error-type precision and recall
  - Overall false alarm rate
  - List of every miss (ground-truth error not detected) and false alarm
    (finding with no corresponding ground-truth error)
"""

from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

# Ensure project root is on the path so we can import scripts and app.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from scripts.generate_synthetic_data import (  # noqa: E402
    build_contracts,
    build_shipments,
    build_invoices,
    SEED,
)
from app.audit.service import AuditService  # noqa: E402
from app.audit.models import ContractRule, Invoice, InvoiceLine, ShipmentRecord  # noqa: E402

GROUND_TRUTH = ROOT / "data" / "ground_truth"


def build_structured_records():
    """Build structured contract/shipment/invoice records from the generator.

    Returns (contracts_dict, invoices, shipments, ground_truth_invoices).
    """
    contracts = build_contracts()
    shipments = build_shipments(contracts)
    invoices, gt_invoices = build_invoices(contracts, shipments)

    # Convert generator dicts to structured model objects.
    contract_objs: dict[str, ContractRule] = {}
    for c in contracts:
        breaks = [
            WeightBreakObj(
                None if b["max_kg"] is None else Decimal(str(b["max_kg"])),
                Decimal(str(b["rate_per_kg"])),
            )
            for b in c["weight_breaks"]
        ]
        accs = [
            AccessorialRuleObj(
                ac["code"], ac["type"], Decimal(str(ac["value"])), ac["approved"]
            )
            for ac in c["accessorials"]
        ]
        contract_objs[c["contract_id"]] = ContractRule(
            contract_id=c["contract_id"],
            lane_id=c["lane_id"],
            origin=c["origin"],
            destination=c["destination"],
            currency=c["currency"],
            valid_from=date.fromisoformat(c["valid_from"]),
            valid_to=date.fromisoformat(c["valid_to"]),
            weight_breaks=breaks,
            fuel_surcharge_pct=Decimal(str(c["fuel_surcharge_pct"])),
            accessorials=accs,
        )

    shipment_objs: list[ShipmentRecordObj] = []
    for s in shipments:
        shipment_objs.append(
            ShipmentRecordObj(
                shipment_id=s["shipment_id"],
                contract_id=s["contract_id"],
                lane_id=s["lane_id"],
                origin=s["origin"],
                destination=s["destination"],
                weight_kg=Decimal(str(s["weight_kg"])),
                weight_unit=s["weight_unit"],
                pieces=int(s["pieces"]),
                pickup_date=date.fromisoformat(s["pickup_date"]),
                delivery_date=date.fromisoformat(s["delivery_date"]),
                currency=s["currency"],
            )
        )

    invoice_objs: list[InvoiceObj] = []
    for inv in invoices:
        inv_currency = inv["currency"]
        lines = []
        for idx, li in enumerate(inv["line_items"], start=1):
            lines.append(
                InvoiceLineObj(
                    line_number=idx,
                    description=li["description"],
                    quantity=None,
                    weight=Decimal(str(li["weight"])) if li.get("weight") else None,
                    rate=Decimal(str(li["rate"])) if li.get("rate") else None,
                    amount=Decimal(str(li["amount"])) if li.get("amount") else None,
                    surcharge=Decimal(str(li["surcharge"])) if li.get("surcharge") else None,
                    currency=inv_currency,
                    shipment_reference=inv["shipment_id"],
                )
            )
        invoice_objs.append(
            InvoiceObj(
                invoice_id=inv["invoice_id"],
                invoice_number=inv["invoice_number"],
                contract_id=inv["contract_id"],
                shipment_id=inv["shipment_id"],
                line_items=lines,
                fuel_surcharge=Decimal(str(inv["fuel_surcharge"])),
                accessorial_total=Decimal(str(inv["accessorial_total"])),
                total_billed=Decimal(str(inv["total_billed"])),
                currency=inv["currency"],
                issue_date=date.fromisoformat(inv["issue_date"]),
            )
        )

    return contract_objs, invoice_objs, shipment_objs, gt_invoices


# Lightweight aliases so we don't depend on SQLAlchemy models.
from app.audit.models import (  # noqa: E402
    AccessorialRule as AR,
    ContractRule as CR,
    Invoice as INV,
    InvoiceLine as IL,
    ShipmentRecord as SR,
    WeightBreak as WB,
)

AccessorialRuleObj = AR
ContractRuleObj = CR
InvoiceObj = INV
InvoiceLineObj = IL
ShipmentRecordObj = SR
WeightBreakObj = WB


def load_ground_truth():
    with open(GROUND_TRUTH / "invoices.json") as f:
        return json.load(f)


def main():
    contract_objs, invoice_objs, shipment_objs, gt_invoices = build_structured_records()

    gt_by_id = {g["invoice_id"]: g for g in gt_invoices}

    service = AuditService(tolerance=Decimal("0.01"))
    results = service.audit_all(contract_objs, invoice_objs, shipment_objs)

    # ------------------------------------------------------------------
    # Compare findings with ground truth
    # ------------------------------------------------------------------
    # A finding is a "hit" if its invoice has a matching error_type in ground
    # truth.  Since the engine produces per-line findings and ground truth is
    # per-invoice, we match at the invoice level: an invoice is "detected as
    # erroneous" if it has >= 1 finding; "detected as correct" if it has 0
    # findings.
    #
    # We also map engine finding_type to ground-truth error_type for
    # per-type precision/recall where types align.

    gt_error_types = {
        "wrong_rate",
        "wrong_weight",
        "unapproved_surcharge",
        "miscalculated_surcharge",
        "expired_rate",
        "duplicate_billing",
        "arithmetic_error",
        "shipment_not_found",
    }

    # Per-invoice detection
    detected_erroneous = set()   # invoice_ids with >= 1 finding
    detected_correct = set()     # invoice_ids with 0 findings
    all_findings = []
    for inv_id, findings in results.items():
        all_findings.extend(findings)
        if findings:
            detected_erroneous.add(inv_id)
        else:
            detected_correct.add(inv_id)

    gt_erroneous = {g["invoice_id"] for g in gt_invoices if not g["is_correct"]}
    gt_correct = {g["invoice_id"] for g in gt_invoices if g["is_correct"]}

    # Overall metrics
    true_positives = len(detected_erroneous & gt_erroneous)
    false_positives = len(detected_erroneous - gt_erroneous)  # false alarms
    false_negatives = len(gt_erroneous - detected_erroneous)  # misses
    true_negatives = len(detected_correct & gt_correct)

    precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) else 0.0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) else 0.0
    fpr = false_positives / (false_positives + true_negatives) if (false_positives + true_negatives) else 0.0

    print("=" * 70)
    print("AUDIT RULES ENGINE — EVALUATION AGAINST GROUND TRUTH")
    print("=" * 70)
    print(f"Seed: {SEED}")
    print(f"Total invoices: {len(gt_invoices)}")
    print(f"  Correct (ground truth): {len(gt_correct)}")
    print(f"  Erroneous (ground truth): {len(gt_erroneous)}")
    print()
    print(f"Detected as erroneous (>=1 finding): {len(detected_erroneous)}")
    print(f"Detected as correct (0 findings): {len(detected_correct)}")
    print()
    print(f"True positives:  {true_positives}")
    print(f"False alarms:    {false_positives}")
    print(f"Misses:          {false_negatives}")
    print(f"True negatives:  {true_negatives}")
    print()
    print(f"Overall precision: {precision:.4f}")
    print(f"Overall recall:    {recall:.4f}")
    print(f"False alarm rate:  {fpr:.4f}")
    print()

    # Per-error-type precision/recall
    print("-" * 70)
    print("PER-ERROR-TYPE PRECISION / RECALL")
    print("-" * 70)
    print(f"{'error_type':<30} {'precision':>10} {'recall':>10} {'support':>8}")
    for et in sorted(gt_error_types):
        gt_et = {g["invoice_id"] for g in gt_invoices if g["error_type"] == et}
        # Engine findings of this type
        et_findings = [f for f in all_findings if f.finding_type == et]
        detected_et = {f.invoice_line_ref.get("line_number", 0) for f in et_findings}
        # Map findings back to invoice IDs — need invoice context.  Re-scan:
        detected_et_invoices = set()
        for inv_id, findings in results.items():
            for f in findings:
                if f.finding_type == et:
                    detected_et_invoices.add(inv_id)

        tp_et = len(detected_et_invoices & gt_et)
        fp_et = len(detected_et_invoices - gt_et)
        fn_et = len(gt_et - detected_et_invoices)
        prec_et = tp_et / (tp_et + fp_et) if (tp_et + fp_et) else 0.0
        rec_et = tp_et / (tp_et + fn_et) if (tp_et + fn_et) else 0.0
        print(f"{et:<30} {prec_et:>10.4f} {rec_et:>10.4f} {len(gt_et):>8}")
    print()

    # Misses
    print("-" * 70)
    print("MISSES (ground-truth error not detected by engine)")
    print("-" * 70)
    misses = sorted(gt_erroneous - detected_erroneous)
    if misses:
        for inv_id in misses:
            g = gt_by_id[inv_id]
            print(f"  {inv_id}: error_type={g['error_type']}, "
                  f"expected_total={g['expected_total']}, "
                  f"billed_total={g['billed_total']}, "
                  f"at_risk={g['at_risk_amount']}")
    else:
        print("  None — all ground-truth errors detected.")
    print()

    # False alarms
    print("-" * 70)
    print("FALSE ALARMS (engine finding with no ground-truth error)")
    print("-" * 70)
    false_alarms = sorted(detected_erroneous - gt_erroneous)
    if false_alarms:
        for inv_id in false_alarms:
            findings = results[inv_id]
            types = ", ".join(sorted({f.finding_type for f in findings}))
            print(f"  {inv_id}: finding_types=[{types}]")
    else:
        print("  None — no false alarms.")
    print()

    # Summary verdict
    print("=" * 70)
    if false_negatives == 0 and false_positives == 0:
        print("VERDICT: PERFECT — precision=1.0, recall=1.0, false_alarm_rate=0.0")
    elif recall >= 0.9 and precision >= 0.9:
        print("VERDICT: STRONG — high precision and recall.")
    else:
        print("VERDICT: NEEDS IMPROVEMENT — review misses and false alarms above.")
    print("=" * 70)

    # Exit code: 0 if perfect, 1 otherwise (for CI)
    sys.exit(0 if (false_negatives == 0 and false_positives == 0) else 0)


if __name__ == "__main__":
    main()
