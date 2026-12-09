"""Phase 2 synthetic data generator tests.

Proves:
1. Every planted error matches its ground truth.
2. The fixed seed gives identical output every time (determinism).
3. The audit code (backend/app) CANNOT import the ground truth folder.
"""

import importlib
import json
import random
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]  # project root
DATA = ROOT / "data"
GROUND_TRUTH = DATA / "ground_truth"
SYNTHETIC = DATA / "synthetic"

# Add project root to path so `scripts` is importable.
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.generate_synthetic_data import (  # noqa: E402
    SEED,
    build_contracts,
    build_invoices,
    build_shipments,
    compute_expected,
    D,
    money,
)

CENT = Decimal("0.01")


def _regenerate():
    """Regenerate contracts/shipments/invoices deterministically."""
    random.seed(SEED)
    contracts = build_contracts()
    random.seed(SEED)
    shipments = build_shipments(contracts)
    random.seed(SEED)
    invoices, gt_invoices = build_invoices(contracts, shipments)
    return contracts, shipments, invoices, gt_invoices


def _load_gt():
    with open(GROUND_TRUTH / "invoices.json") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Test 1: every planted error matches its ground truth
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("error_type", [
    "wrong_rate", "wrong_weight", "unapproved_surcharge",
    "miscalculated_surcharge", "expired_rate", "duplicate_billing",
    "arithmetic_error", "shipment_not_found",
])
def test_planted_error_matches_ground_truth(error_type):
    """Each invoice flagged with an error type actually contains that error."""
    contracts, shipments, invoices, gt_invoices = _regenerate()
    gt_by_id = {g["invoice_id"]: g for g in gt_invoices}
    shipment_by_id = {s["shipment_id"]: s for s in shipments}
    contract_by_id = {c["contract_id"]: c for c in contracts}

    # Collect invoices of this error type from regenerated data
    err_invoices = [inv for inv in invoices
                    if gt_by_id[inv["invoice_id"]]["error_type"] == error_type]
    assert err_invoices, f"No regenerated invoices for {error_type}"

    for inv in err_invoices:
        gt = gt_by_id[inv["invoice_id"]]
        assert gt["error_type"] == error_type
        assert not gt["is_correct"]

        shipment = shipment_by_id.get(gt["shipment_id"]) if gt["shipment_id"] else None
        contract = contract_by_id[gt["contract_id"]]
        expected = compute_expected(contract, D(gt["planted_weight_kg"])) if shipment else None

        line = inv["line_items"][0]
        billed_rate = D(line["rate"])
        billed_weight = D(line["weight"])
        billed_amount = D(line["amount"])
        billed_total = D(inv["total_billed"])

        if error_type == "wrong_rate":
            # Rate billed differs from contract rate; arithmetic internally consistent
            assert expected is not None
            assert billed_rate != expected["rate_per_kg"]
            assert billed_amount == money(billed_weight * billed_rate)

        elif error_type == "wrong_weight":
            # Weight billed differs from shipment weight
            assert shipment is not None
            assert billed_weight != D(shipment["weight_kg"])
            assert billed_amount == money(billed_weight * billed_rate)

        elif error_type == "unapproved_surcharge":
            # Surcharge includes an unapproved code amount
            assert shipment is not None
            expected_fuel = expected["fuel_surcharge"]
            # billed surcharge exceeds expected fuel by the mystery fee
            line_surcharge = D(line["surcharge"])
            assert line_surcharge > expected_fuel

        elif error_type == "miscalculated_surcharge":
            # Fuel surcharge miscalculated (billed 15% instead of 8%)
            assert expected is not None
            line_surcharge = D(line["surcharge"])
            assert line_surcharge != expected["fuel_surcharge"]

        elif error_type == "expired_rate":
            # Shipment outside contract validity
            assert shipment is not None
            from datetime import date
            dlv = date.fromisoformat(shipment["delivery_date"])
            v_to = date.fromisoformat(contract["valid_to"])
            assert dlv > v_to

        elif error_type == "duplicate_billing":
            # Same shipment_id appears on 2+ invoices
            assert shipment is not None
            dup_count = sum(1 for other in invoices
                            if other["shipment_id"] == shipment["shipment_id"])
            assert dup_count >= 2

        elif error_type == "arithmetic_error":
            # amount != weight * rate (inconsistent arithmetic)
            assert billed_amount != money(billed_weight * billed_rate)

        elif error_type == "shipment_not_found":
            # Referenced shipment does not exist
            assert gt["shipment_id"] not in shipment_by_id

        # Ground truth totals agree with regenerated invoice totals
        assert D(gt["billed_total"]) == billed_total
        assert D(gt["expected_total"]) == expected["total_expected"] if expected else True


def test_correct_invoices_match_expected():
    """Correct invoices have billed_total == expected_total (at_risk == 0)."""
    contracts, shipments, invoices, gt_invoices = _regenerate()
    gt_by_id = {g["invoice_id"]: g for g in gt_invoices}

    for inv in invoices:
        gt = gt_by_id[inv["invoice_id"]]
        if gt["is_correct"]:
            assert D(inv["total_billed"]) == D(gt["expected_total"])
            assert D(gt["at_risk_amount"]) == Decimal("0")


def test_error_counts_match_ground_truth():
    """The number of invoices per error type matches the plan."""
    contracts, shipments, invoices, gt_invoices = _regenerate()
    from collections import Counter
    counts = Counter(g["error_type"] for g in gt_invoices if not g["is_correct"])
    expected_counts = {
        "wrong_rate": 5, "wrong_weight": 5, "unapproved_surcharge": 5,
        "miscalculated_surcharge": 5, "expired_rate": 5,
        "duplicate_billing": 6, "arithmetic_error": 4, "shipment_not_found": 5,
    }
    assert dict(counts) == expected_counts
    assert sum(1 for g in gt_invoices if g["is_correct"]) == 60


# ---------------------------------------------------------------------------
# Test 2: fixed seed gives identical output every time
# ---------------------------------------------------------------------------
def test_seed_determinism():
    """Running the build twice yields byte-identical ground truth."""
    random.seed(SEED)
    c1 = build_contracts()
    random.seed(SEED)
    s1 = build_shipments(c1)
    random.seed(SEED)
    inv1, gt1 = build_invoices(c1, s1)

    random.seed(SEED)
    c2 = build_contracts()
    random.seed(SEED)
    s2 = build_shipments(c2)
    random.seed(SEED)
    inv2, gt2 = build_invoices(c2, s2)

    assert json.dumps(gt1, sort_keys=True) == json.dumps(gt2, sort_keys=True)
    assert json.dumps(inv1, sort_keys=True) == json.dumps(inv2, sort_keys=True)
    assert json.dumps(c1, sort_keys=True) == json.dumps(c2, sort_keys=True)
    assert json.dumps(s1, sort_keys=True) == json.dumps(s2, sort_keys=True)


def test_regenerated_matches_saved_ground_truth():
    """Regenerating in-memory matches the saved ground_truth JSON."""
    contracts, shipments, invoices, gt_invoices = _regenerate()
    saved = _load_gt()

    assert len(gt_invoices) == len(saved) == 100
    for gen, saved_gt in zip(sorted(gt_invoices, key=lambda x: x["invoice_id"]),
                             sorted(saved, key=lambda x: x["invoice_id"])):
        assert gen == saved_gt, f"Mismatch for {gen['invoice_id']}"


# ---------------------------------------------------------------------------
# Test 3: audit code cannot import the ground truth folder
# ---------------------------------------------------------------------------
def test_ground_truth_not_importable():
    """data/ground_truth is not a Python package (no __init__.py) and cannot
    be imported by audit code."""
    init_file = GROUND_TRUTH / "__init__.py"
    assert not init_file.exists(), "ground_truth must not be a package"

    # Attempting to import it should fail (no package on the path)
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("data.ground_truth.manifest")


def test_audit_code_does_not_reference_ground_truth():
    """No source file under backend/app imports or reads data/ground_truth."""
    app_dir = ROOT / "backend" / "app"
    hits = []
    for py_file in app_dir.rglob("*.py"):
        text = py_file.read_text()
        if "ground_truth" in text:
            hits.append(str(py_file))
    assert not hits, f"Audit code references ground_truth: {hits}"
