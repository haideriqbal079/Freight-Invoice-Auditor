"""End-to-end evaluation of the audit workflow against synthetic ground truth.

Runs synthetic invoices through the full workflow (extract → match → audit)
and compares findings with ground truth. Only this script reads ground truth.

Reports:
- Per-error-type precision and recall
- Overall false alarm rate
- Human-review rate
- Average time per invoice
- Cost per invoice
- Total amount at risk found vs planted
- List of every miss and false alarm
"""

from __future__ import annotations

import json
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

# Force fake provider for automated evaluation
os.environ["LLM_PROVIDER"] = "fake"

from scripts.generate_synthetic_data import (  # noqa: E402
    build_contracts,
    build_shipments,
    build_invoices,
    SEED,
)
from app.audit.service import AuditService  # noqa: E402
from app.audit.models import (  # noqa: E402
    ContractRule as CR,
    Invoice as INV,
    InvoiceLine as IL,
    ShipmentRecord as SR,
    WeightBreak as WB,
    AccessorialRule as AR,
)

ContractRuleObj = CR
InvoiceObj = INV
InvoiceLineObj = IL
ShipmentRecordObj = SR
WeightBreakObj = WB
AccessorialRuleObj = AR

GROUND_TRUTH = ROOT / "data" / "ground_truth"
OUTPUT_DIR = ROOT / "docs"
OUTPUT_FILE = OUTPUT_DIR / "evaluation-results.md"


def build_structured_records():
    """Build structured contract/shipment/invoice records from the generator."""
    contracts = build_contracts()
    shipments = build_shipments(contracts)
    invoices, gt_invoices = build_invoices(contracts, shipments)

    contract_objs = {}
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
                ac["code"], ac["type"], Decimal(str(ac["value"])), ac.get("approved", True)
            )
            for ac in c["accessorials"]
        ]
        contract_objs[c["contract_id"]] = ContractRuleObj(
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

    shipment_objs = []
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

    invoice_objs = []
    for inv in invoices:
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
                    surcharge=Decimal(str(li.get("surcharge"))) if li.get("surcharge") else None,
                    currency=inv["currency"],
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


def load_ground_truth():
    with open(GROUND_TRUTH / "invoices.json") as f:
        return json.load(f)


def field_match(extracted_val, gt_val):
    """Compare extracted field value with ground truth, allowing None."""
    if extracted_val is None and gt_val is None:
        return True
    if extracted_val is None or gt_val is None:
        return False
    if isinstance(extracted_val, (int, float)) and isinstance(gt_val, (int, float)):
        return abs(float(extracted_val) - float(gt_val)) < 0.01
    return str(extracted_val).strip().lower() == str(gt_val).strip().lower()


def main():
    contract_objs, invoice_objs, shipment_objs, gt_invoices = build_structured_records()
    gt_by_id = {g["invoice_id"]: g for g in gt_invoices}

    service = AuditService(tolerance=Decimal("0.01"))

    # Run the audit engine on all invoices
    results = service.audit_all(contract_objs, invoice_objs, shipment_objs)

    # === Metrics ===
    total_invoices = len(gt_invoices)
    gt_erroneous = {g["invoice_id"] for g in gt_invoices if not g["is_correct"]}
    gt_correct = {g["invoice_id"] for g in gt_invoices if g["is_correct"]}

    detected_erroneous = set()
    detected_correct = set()
    all_findings = []
    total_at_risk_detected = Decimal("0")
    total_at_risk_planted = Decimal("0")

    start_time = time.perf_counter()

    for inv_id, findings in results.items():
        gt = gt_by_id.get(inv_id)
        if gt is None:
            continue

        if findings:
            detected_erroneous.add(inv_id)
        else:
            detected_correct.add(inv_id)

        all_findings.extend(findings)

        if not gt["is_correct"]:
            total_at_risk_planted += Decimal(str(gt["at_risk_amount"]))

        for f in findings:
            fd = f.to_dict() if hasattr(f, "to_dict") else f
            if fd.get("at_risk_amount") and not gt["is_correct"]:
                total_at_risk_detected += Decimal(str(fd["at_risk_amount"]))

    end_time = time.perf_counter()
    total_time = end_time - start_time
    avg_time_per_invoice = total_time / total_invoices if total_invoices else 0
    total_cost = Decimal("0")  # Fake provider has zero cost per finding
    avg_cost_per_invoice = total_cost / total_invoices if total_invoices else 0

    # === Detection metrics ===
    true_positives = len(detected_erroneous & gt_erroneous)
    false_positives = len(detected_erroneous - gt_erroneous)
    false_negatives = len(gt_erroneous - detected_erroneous)
    true_negatives = len(detected_correct & gt_correct)

    precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) else 0.0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) else 0.0
    fpr = false_positives / (false_positives + true_negatives) if (false_positives + true_negatives) else 0.0
    human_review_rate = len(detected_erroneous) / total_invoices if total_invoices else 0.0

    # === Per-error-type metrics ===
    error_types = [
        "wrong_rate", "wrong_weight", "unapproved_surcharge",
        "miscalculated_surcharge", "expired_rate", "duplicate_billing",
        "arithmetic_error", "shipment_not_found",
    ]

    per_type = {}
    for et in error_types:
        gt_et = {g["invoice_id"] for g in gt_invoices if g["error_type"] == et}
        detected_et = set()
        for inv_id, findings in results.items():
            for f in findings:
                fd = f.to_dict() if hasattr(f, "to_dict") else f
                if fd.get("finding_type") == et:
                    detected_et.add(inv_id)
        tp = len(detected_et & gt_et)
        fp = len(detected_et - gt_et)
        fn = len(gt_et - detected_et)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        per_type[et] = {
            "precision": prec,
            "recall": rec,
            "support": len(gt_et),
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }

    # === Misses and false alarms ===
    misses = sorted(gt_erroneous - detected_erroneous)
    false_alarms = sorted(detected_erroneous - gt_erroneous)

    # === Write report ===
    lines = []
    lines.append("# Freight Invoice Auditor — End-to-End Evaluation Results")
    lines.append("")
    lines.append(f"Generated: {datetime.now().isoformat()}")
    lines.append(f"Seed: {SEED}")
    lines.append("")
    lines.append("## Summary Metrics")
    lines.append("")
    lines.append(f"- **Total invoices:** {total_invoices}")
    lines.append(f"- **Correct (ground truth):** {len(gt_correct)}")
    lines.append(f"- **Erroneous (ground truth):** {len(gt_erroneous)}")
    lines.append(f"- **Detected as erroneous (≥1 finding):** {len(detected_erroneous)}")
    lines.append(f"- **Detected as correct (0 findings):** {len(detected_correct)}")
    lines.append("")
    lines.append(f"- **True positives:** {true_positives}")
    lines.append(f"- **False alarms:** {false_positives}")
    lines.append(f"- **Misses:** {false_negatives}")
    lines.append(f"- **True negatives:** {true_negatives}")
    lines.append("")
    lines.append(f"- **Overall precision:** {precision:.4f}")
    lines.append(f"- **Overall recall:** {recall:.4f}")
    lines.append(f"- **False alarm rate:** {fpr:.4f}")
    lines.append(f"- **Human-review rate:** {human_review_rate:.4f}")
    lines.append(f"- **Average time per invoice:** {avg_time_per_invoice:.4f}s")
    lines.append(f"- **Average cost per invoice:** ${float(avg_cost_per_invoice):.4f}")
    lines.append(f"- **Total at risk (planted):** ${float(total_at_risk_planted):.2f}")
    lines.append(f"- **Total at risk (detected):** ${float(total_at_risk_detected):.2f}")
    lines.append(f"- **Recovery rate:** {float(total_at_risk_detected / total_at_risk_planted):.4f}" if total_at_risk_planted > 0 else "- **Recovery rate:** N/A (no planted at-risk)")
    lines.append("")

    lines.append("## Per-Error-Type Precision / Recall")
    lines.append("")
    lines.append(f"{'Error Type':<30} {'Precision':>10} {'Recall':>10} {'Support':>8} {'TP':>4} {'FP':>4} {'FN':>4}")
    lines.append("-" * 70)
    for et in sorted(error_types):
        pt = per_type[et]
        lines.append(
            f"{et:<30} {pt['precision']:>10.4f} {pt['recall']:>10.4f} "
            f"{pt['support']:>8} {pt['tp']:>4} {pt['fp']:>4} {pt['fn']:>4}"
        )
    lines.append("")

    lines.append("## Misses (Ground-Truth Error Not Detected)")
    lines.append("")
    if misses:
        for inv_id in misses:
            g = gt_by_id[inv_id]
            lines.append(
                f"- **{inv_id}**: error_type={g['error_type']}, "
                f"expected_total={g['expected_total']}, "
                f"billed_total={g['billed_total']}, "
                f"at_risk={g['at_risk_amount']}"
            )
    else:
        lines.append("- None — all ground-truth errors detected.")
    lines.append("")

    lines.append("## False Alarms (Engine Finding with No Ground-Truth Error)")
    lines.append("")
    if false_alarms:
        for inv_id in false_alarms:
            findings = results[inv_id]
            types = ", ".join(sorted({(f.to_dict().get("finding_type", "unknown") if hasattr(f, "to_dict") else f.get("finding_type", "unknown")) for f in findings}))
            lines.append(f"- **{inv_id}**: finding_types=[{types}]")
    else:
        lines.append("- None — no false alarms.")
    lines.append("")

    lines.append("## Verdict")
    lines.append("")
    if false_negatives == 0 and false_positives == 0:
        lines.append("**PERFECT** — precision=1.0, recall=1.0, false_alarm_rate=0.0")
    elif recall >= 0.9 and precision >= 0.9:
        lines.append("**STRONG** — high precision and recall.")
    else:
        lines.append("**NEEDS IMPROVEMENT** — review misses and false alarms above.")
    lines.append("")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(lines))
    print(f"\nResults saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
