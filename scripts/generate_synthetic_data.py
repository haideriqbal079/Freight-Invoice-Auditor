#!/usr/bin/env python3
"""Synthetic data generator for Freight Invoice Auditor MVP.

Deterministic (fixed seed). All money uses Decimal.
Ground truth lives in data/ground_truth/  (audit system NEVER reads this).
Synthetic ingest files live in data/synthetic/.

Outputs:
- data/synthetic/contracts/*.pdf      rate agreements (contracts)
- data/synthetic/shipments.csv        shipment records
- data/synthetic/invoices/*.pdf       ~100 invoices, 3 layouts, some scanned/rotated
- data/ground_truth/*.json            ground truth (audit system NEVER reads)
- data/seed/*.json                    demo seed data for database loading

Error mix (40 erroneous of 100 invoices):
  wrong_rate, wrong_weight, unapproved_surcharge, miscalculated_surcharge,
  expired_rate, duplicate_billing, arithmetic_error, shipment_not_found
Correct (60 invoices), including tricky valid cases:
  weight-break boundaries, rate changes near expiry dates, rounding edge cases.
"""

import csv
import json
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import inch

# ---------------------------------------------------------------------------
# Paths & seed
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SYNTHETIC = DATA / "synthetic"
GROUND_TRUTH = DATA / "ground_truth"

SEED = 20260101
random.seed(SEED)

CENT = Decimal("0.01")


def D(x):
    """Decimal from a str/int/float (avoid float representation issues)."""
    return Decimal(str(x))


def money(x):
    """Quantize to 2 dp, half-up (deterministic)."""
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# Fictional master data
# ---------------------------------------------------------------------------
CARRIERS = [
    "Alpha Freight Lines",
    "Blue Ocean Shipping Co.",
    "Capital Cargo Express",
    "Delta Global Logistics",
    "Eagle International Freight",
    "Falcon Cargo Services",
]

LANES = [
    {"lane_id": "LANE-US-EU", "origin": "New York, NY", "destination": "London, UK"},
    {"lane_id": "LANE-EU-APAC", "origin": "Hamburg, DE", "destination": "Singapore, SG"},
    {"lane_id": "LANE-APAC-US", "origin": "Shanghai, CN", "destination": "Los Angeles, CA"},
    {"lane_id": "LANE-US-LATAM", "origin": "Miami, FL", "destination": "Sao Paulo, BR"},
    {"lane_id": "LANE-EU-ME", "origin": "Rotterdam, NL", "destination": "Dubai, AE"},
    {"lane_id": "LANE-US-APAC", "origin": "Seattle, WA", "destination": "Tokyo, JP"},
]

APPROVED_ACCESSORIAL_CODES = {"FUEL", "WEEKEND_PICKUP", "INSURANCE", "HAZMAT", "RESIDENTIAL_DELIVERY"}

ERROR_TYPES = [
    "wrong_rate",
    "wrong_weight",
    "unapproved_surcharge",
    "miscalculated_surcharge",
    "expired_rate",
    "duplicate_billing",
    "arithmetic_error",
    "shipment_not_found",
]

NUM_INVOICES = 100
NUM_CORRECT = 60
NUM_ERRONEOUS = NUM_INVOICES - NUM_CORRECT  # 40


# ---------------------------------------------------------------------------
# Money / rating helpers
# ---------------------------------------------------------------------------
def rate_for_weight(contract, weight_kg):
    """Return the applicable rate_per_kg (Decimal) for a shipment weight."""
    for br in contract["weight_breaks"]:
        if br["max_kg"] is None or weight_kg <= D(br["max_kg"]):
            return D(br["rate_per_kg"])
    # fall back to last break
    return D(contract["weight_breaks"][-1]["rate_per_kg"])


def compute_expected(contract, weight_kg, accessorial_codes=None):
    """Compute expected base/fuel/accessorial/total for a shipment under a contract.

    Returns dict of Decimals.
    """
    rate = rate_for_weight(contract, weight_kg)
    base = money(weight_kg * rate)
    fuel_pct = D(contract["fuel_surcharge_pct"])
    fuel = money(base * fuel_pct)

    accessorial_total = Decimal("0")
    accessorial_detail = []
    if accessorial_codes:
        for ac in contract["accessorials"]:
            if ac["code"] in accessorial_codes:
                if ac["type"] == "flat":
                    amt = money(D(ac["value"]))
                else:  # pct of base
                    amt = money(base * D(ac["value"]))
                accessorial_total += amt
                accessorial_detail.append({"code": ac["code"], "amount": amt})

    total = money(base + fuel + accessorial_total)
    return {
        "rate_per_kg": rate,
        "base_amount": base,
        "fuel_surcharge": fuel,
        "accessorial_total": accessorial_total,
        "accessorial_detail": accessorial_detail,
        "total_expected": total,
    }


# ---------------------------------------------------------------------------
# Contracts
# ---------------------------------------------------------------------------
def build_contracts():
    random.seed(SEED)
    contracts = []
    for i, lane in enumerate(LANES, start=1):
        carrier = CARRIERS[(i - 1) % len(CARRIERS)]
        currency = "USD"
        valid_from = date(2025, 1, 1)
        valid_to = date(2026, 12, 31)

        # Three weight breaks with decreasing per-kg rates (volume discount)
        weight_breaks = [
            {"max_kg": "100", "rate_per_kg": "9.00"},
            {"max_kg": "500", "rate_per_kg": "7.50"},
            {"max_kg": None, "rate_per_kg": "6.25"},
        ]

        contracts.append({
            "contract_id": f"CONT-{i:03d}",
            "carrier": carrier,
            "lane_id": lane["lane_id"],
            "origin": lane["origin"],
            "destination": lane["destination"],
            "currency": currency,
            "valid_from": valid_from.isoformat(),
            "valid_to": valid_to.isoformat(),
            "weight_breaks": weight_breaks,
            "fuel_surcharge_pct": "0.08",  # 8% approved
            "accessorials": [
                {"code": "FUEL", "type": "pct", "value": "0.08", "approved": True},
                {"code": "WEEKEND_PICKUP", "type": "flat", "value": "75.00", "approved": True},
                {"code": "INSURANCE", "type": "pct", "value": "0.03", "approved": True},
                {"code": "HAZMAT", "type": "flat", "value": "150.00", "approved": True},
                {"code": "RESIDENTIAL_DELIVERY", "type": "flat", "value": "40.00", "approved": True},
                {"code": "MYSTERY_FEE", "type": "flat", "value": "99.99", "approved": False},
            ],
        })
    return contracts


def draw_contract_pdf(c, contract):
    """Layout for a contract PDF (single simple layout)."""
    w, h = letter
    c.setTitle(f"Rate Agreement {contract['contract_id']}")
    c.setFont("Helvetica-Bold", 16)
    c.drawString(0.75 * inch, h - 0.8 * inch, "RATE AGREEMENT / CONTRACT")
    c.setFont("Helvetica", 10)
    c.drawString(0.75 * inch, h - 1.1 * inch, f"Contract ID: {contract['contract_id']}")
    c.drawString(0.75 * inch, h - 1.3 * inch, f"Carrier: {contract['carrier']}")
    c.drawString(0.75 * inch, h - 1.5 * inch, f"Lane: {contract['lane_id']}  ({contract['origin']} -> {contract['destination']})")
    c.drawString(0.75 * inch, h - 1.7 * inch, f"Currency: {contract['currency']}")
    c.drawString(0.75 * inch, h - 1.9 * inch, f"Valid From: {contract['valid_from']}    Valid To: {contract['valid_to']}")

    y = h - 2.4 * inch
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.75 * inch, y, "Weight Breaks (rate per kg):")
    y -= 0.25 * inch
    c.setFont("Helvetica", 10)
    for br in contract["weight_breaks"]:
        maxkg = br["max_kg"] if br["max_kg"] is not None else "Any"
        c.drawString(1.0 * inch, y, f"Up to {maxkg} kg:  ${br['rate_per_kg']}/kg")
        y -= 0.22 * inch

    y -= 0.15 * inch
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.75 * inch, y, "Approved Surcharges:")
    y -= 0.25 * inch
    c.setFont("Helvetica", 10)
    c.drawString(1.0 * inch, y, f"Fuel surcharge: {contract['fuel_surcharge_pct']}% of base (approved)")
    y -= 0.22 * inch
    for ac in contract["accessorials"]:
        if ac["approved"]:
            c.drawString(1.0 * inch, y, f"{ac['code']}: {ac['type']} {ac['value']} (approved)")
            y -= 0.22 * inch

    c.showPage()


# ---------------------------------------------------------------------------
# Shipments
# ---------------------------------------------------------------------------
def build_shipments(contracts):
    """Create shipment records. Some near expiry, some at weight boundaries,
    some outside contract validity (for expired_rate testing)."""
    random.seed(SEED)
    shipments = []
    # Pick a base date window inside contract validity
    start = date(2026, 1, 15)
    valid_from = date(2025, 1, 1)
    valid_to = date(2026, 12, 31)

    n_per_contract = 22  # ~130 shipments across 6 contracts
    idx = 0
    for ci, contract in enumerate(contracts):
        for j in range(n_per_contract):
            idx += 1
            lane = next(l for l in LANES if l["lane_id"] == contract["lane_id"])
            # Weight: mix including boundary values (100, 500) and random
            weight_choice = random.choice([
                D("100.0000"),
                D("500.0000"),
                D(random.uniform(10, 900)).quantize(Decimal("0.0001")),
            ])
            weight_kg = weight_choice

            # Delivery date: mostly inside validity, a few outside (expired)
            if j < 2:
                delivery_date = valid_to + timedelta(days=random.randint(1, 60))  # expired
            elif j < 4:
                delivery_date = valid_to - timedelta(days=random.randint(1, 10))  # near expiry (tricky valid)
            else:
                delivery_date = start + timedelta(days=random.randint(0, 700))

            pickup_date = delivery_date - timedelta(days=random.randint(1, 10))
            pieces = random.randint(1, 20)

            expected = compute_expected(contract, weight_kg)

            shipments.append({
                "shipment_id": f"SHIP-{idx:04d}",
                "contract_id": contract["contract_id"],
                "lane_id": contract["lane_id"],
                "origin": lane["origin"],
                "destination": lane["destination"],
                "weight_kg": str(weight_kg),
                "weight_unit": "kg",
                "pieces": pieces,
                "pickup_date": pickup_date.isoformat(),
                "delivery_date": delivery_date.isoformat(),
                "currency": contract["currency"],
                "rate_per_kg": str(expected["rate_per_kg"]),
                "base_amount": str(expected["base_amount"]),
                "fuel_surcharge": str(expected["fuel_surcharge"]),
                "accessorial_total": str(expected["accessorial_total"]),
                "total_expected": str(expected["total_expected"]),
            })
    return shipments


def write_shipments_csv(shipments):
    path = SYNTHETIC / "shipments.csv"
    fields = [
        "shipment_id", "contract_id", "lane_id", "origin", "destination",
        "weight_kg", "weight_unit", "pieces", "pickup_date", "delivery_date",
        "currency", "rate_per_kg", "base_amount", "fuel_surcharge",
        "accessorial_total", "total_expected",
    ]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for s in shipments:
            writer.writerow(s)
    return path


# ---------------------------------------------------------------------------
# Invoice PDF layouts
# ---------------------------------------------------------------------------
def _header(c, invoice, y, label):
    w = letter[0]
    c.setFillColor(HexColor("#1a3a5c"))
    c.rect(0, y, w, 0.55 * inch, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(0.75 * inch, y + 0.18 * inch, label)
    c.setFont("Helvetica", 9)
    c.drawRightString(w - 0.75 * inch, y + 0.18 * inch, f"{invoice['invoice_number']}  |  {invoice['issue_date']}")
    c.setFillColor(HexColor("#000000"))
    return y - 0.75 * inch


def _footer(c, total):
    w, h = letter
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(w - 0.75 * inch, 0.55 * inch, f"TOTAL: ${total}")
    c.setFont("Helvetica", 8)
    c.drawString(0.75 * inch, 0.35 * inch, "Synthetic freight invoice — Freight Invoice Auditor MVP")


def layout_standard(c, invoice):
    w, h = letter
    y = _header(c, invoice, h - 0.6 * inch, "FREIGHT INVOICE")
    c.setFont("Helvetica", 10)
    c.drawString(0.75 * inch, y, f"Shipment: {invoice['shipment_id']}")
    c.drawString(0.75 * inch, y - 0.22 * inch, f"Contract: {invoice['contract_id']}")
    c.drawString(0.75 * inch, y - 0.44 * inch, f"Currency: {invoice['currency']}")
    y -= 1.0 * inch

    # Line items table
    c.setFont("Helvetica-Bold", 9)
    c.drawString(0.75 * inch, y, "Description")
    c.drawString(4.0 * inch, y, "Weight (kg)")
    c.drawString(5.0 * inch, y, "Rate/kg")
    c.drawString(5.8 * inch, y, "Amount")
    y -= 0.22 * inch
    c.setFont("Helvetica", 9)
    for li in invoice["line_items"]:
        c.drawString(0.75 * inch, y, li["description"])
        c.drawRightString(4.7 * inch, y, str(li["weight"]))
        c.drawRightString(5.6 * inch, y, str(li["rate"]))
        c.drawRightString(7.1 * inch, y, str(li["amount"]))
        y -= 0.24 * inch

    y -= 0.15 * inch
    c.drawString(0.75 * inch, y, "Fuel surcharge:")
    c.drawRightString(7.1 * inch, y, str(invoice["fuel_surcharge"]))
    y -= 0.22 * inch
    c.drawString(0.75 * inch, y, "Accessorials:")
    c.drawRightString(7.1 * inch, y, str(invoice["accessorial_total"]))
    y -= 0.3 * inch
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.75 * inch, y, "Total billed:")
    c.drawRightString(7.1 * inch, y, str(invoice["total_billed"]))

    _footer(c, invoice["total_billed"])
    c.showPage()


def layout_detailed(c, invoice):
    w, h = letter
    y = _header(c, invoice, h - 0.6 * inch, "DETAILED FREIGHT INVOICE")
    c.setFont("Helvetica", 10)
    c.drawString(0.75 * inch, y, f"Consignee: Acme Trading Corp")
    c.drawString(4.0 * inch, y, f"Shipment: {invoice['shipment_id']}")
    c.drawString(0.75 * inch, y - 0.22 * inch, f"Contract: {invoice['contract_id']}")
    c.drawString(4.0 * inch, y - 0.22 * inch, f"Lane: {invoice['lane_id']}")
    c.drawString(0.75 * inch, y - 0.44 * inch, f"Pickup: {invoice['pickup_date']}")
    c.drawString(4.0 * inch, y - 0.44 * inch, f"Delivery: {invoice['delivery_date']}")
    c.drawString(0.75 * inch, y - 0.66 * inch, f"Pieces: {invoice['pieces']}   Currency: {invoice['currency']}")
    y -= 1.25 * inch

    c.setFont("Helvetica-Bold", 9)
    c.drawString(0.75 * inch, y, "Line Item")
    c.drawString(3.0 * inch, y, "Weight (kg)")
    c.drawString(4.0 * inch, y, "Rate/kg")
    c.drawString(4.9 * inch, y, "Base Amt")
    c.drawString(5.9 * inch, y, "Surcharge")
    c.drawString(6.8 * inch, y, "Line Total")
    y -= 0.24 * inch
    c.setFont("Helvetica", 9)
    running = Decimal("0")
    for li in invoice["line_items"]:
        c.drawString(0.75 * inch, y, li["description"])
        c.drawRightString(3.7 * inch, y, str(li["weight"]))
        c.drawRightString(4.7 * inch, y, str(li["rate"]))
        c.drawRightString(5.7 * inch, y, str(li["base_amount"]))
        c.drawRightString(6.6 * inch, y, str(li["surcharge"]))
        c.drawRightString(7.1 * inch, y, str(li["line_total"]))
        running += D(li["line_total"])
        y -= 0.26 * inch

    y -= 0.18 * inch
    c.setFont("Helvetica-Bold", 10)
    c.drawString(0.75 * inch, y, "TOTAL BILLED:")
    c.drawRightString(7.1 * inch, y, str(invoice["total_billed"]))

    _footer(c, invoice["total_billed"])
    c.showPage()


def layout_compact(c, invoice):
    w, h = letter
    y = _header(c, invoice, h - 0.6 * inch, "INVOICE (COMPACT)")
    c.setFont("Helvetica", 9.5)
    lines = [
        f"Invoice: {invoice['invoice_number']}",
        f"Shipment: {invoice['shipment_id']}  |  Contract: {invoice['contract_id']}",
        f"Lane: {invoice['lane_id']}  |  Currency: {invoice['currency']}",
        f"Dates: {invoice['pickup_date']} to {invoice['delivery_date']}",
        f"Pieces: {invoice['pieces']}",
        "",
        "Charges:",
    ]
    for t in lines:
        c.drawString(0.75 * inch, y, t)
        y -= 0.2 * inch
    for li in invoice["line_items"]:
        c.drawString(1.0 * inch, y, f"- {li['description']}: {li['weight']} kg x ${li['rate']} = ${li['amount']}")
        y -= 0.22 * inch
    c.drawString(1.0 * inch, y, f"Fuel surcharge: ${invoice['fuel_surcharge']}")
    y -= 0.22 * inch
    c.drawString(1.0 * inch, y, f"Accessorials: ${invoice['accessorial_total']}")
    y -= 0.28 * inch
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.75 * inch, y, f"Total: ${invoice['total_billed']}")

    _footer(c, invoice["total_billed"])
    c.showPage()


LAYOUTS = [layout_standard, layout_detailed, layout_compact]


def add_scanned_effect(c):
    """Slight rotation + grain to look scanned."""
    angle = random.uniform(0.4, 1.4)
    if random.random() < 0.5:
        angle = -angle
    c.rotate(angle)
    for _ in range(1500):
        x = random.random() * 612
        y = random.random() * 792
        c.setFillColor(random.choice([(0.9, 0.9, 0.9), (0.95, 0.95, 0.95)]))
        c.rect(x, y, 1.2, 1.2, stroke=0, fill=1)
    c.rotate(-angle)


def add_rotated_effect(c):
    """Rotate the page 90 degrees."""
    c.rotate(90)
    # translate so content stays visible after rotation
    c.translate(0, -letter[0])


def render_invoice_pdf(path, invoice, variant):
    c = canvas.Canvas(str(path), pagesize=letter)
    layout = random.choice(LAYOUTS)
    layout(c, invoice)
    if variant == "scanned":
        add_scanned_effect(c)
    elif variant == "rotated":
        add_rotated_effect(c)
    c.save()


# ---------------------------------------------------------------------------
# Invoice generation
# ---------------------------------------------------------------------------
def build_invoices(contracts, shipments):
    """Build 100 invoices: 60 correct, 40 with planted errors.

    Returns (invoices, ground_truth_invoices).
    """
    random.seed(SEED)
    # Index shipments by contract for easy lookup
    by_contract = {}
    for s in shipments:
        by_contract.setdefault(s["contract_id"], []).append(s)

    all_shipment_ids = {s["shipment_id"] for s in shipments}
    nonexistent_ids = [f"SHIP-9{idx:03d}" for idx in range(1, 6)]  # not in shipments
    contract_by_id = {c["contract_id"]: c for c in contracts}
    # Shipments whose delivery is outside contract validity (for expired_rate)
    expired_shipments = [
        s for s in shipments
        if date.fromisoformat(s["delivery_date"]) > date.fromisoformat(
            contract_by_id[s["contract_id"]]["valid_to"])
    ]

    invoices = []
    gt_invoices = []

    # Error assignment: 40 erroneous invoices across error types
    # wrong_rate(5), wrong_weight(5), unapproved_surcharge(5),
    # miscalculated_surcharge(5), expired_rate(5),
    # duplicate_billing(3 shipments x2=6 invoices), arithmetic_error(4),
    # shipment_not_found(5)  => 40
    erroneous_plan = (
        ["wrong_rate"] * 5
        + ["wrong_weight"] * 5
        + ["unapproved_surcharge"] * 5
        + ["miscalculated_surcharge"] * 5
        + ["expired_rate"] * 5
        + ["duplicate_billing"] * 6
        + ["arithmetic_error"] * 4
        + ["shipment_not_found"] * 5
    )
    random.shuffle(erroneous_plan)

    invoice_idx = 0
    dup_shipments = random.sample(shipments, 3)  # shipments to double-bill
    dup_counter = {s["shipment_id"]: 0 for s in dup_shipments}

    correct_count = 0
    erroneous_count = 0

    while invoice_idx < NUM_INVOICES:
        invoice_idx += 1
        inv_id = f"INV-{invoice_idx:04d}"
        inv_number = f"FI-{invoice_idx:04d}"

        if erroneous_count < NUM_ERRONEOUS and erroneous_plan:
            error_type = erroneous_plan.pop()
            erroneous_count += 1
        else:
            error_type = None
            correct_count += 1

        # Pick a shipment (or none for shipment_not_found)
        if error_type == "shipment_not_found":
            shipment = None
            contract = random.choice(contracts)
        elif error_type == "expired_rate":
            shipment = random.choice(expired_shipments)
            contract = contract_by_id[shipment["contract_id"]]
        else:
            if error_type == "duplicate_billing":
                shipment = random.choice(dup_shipments)
            else:
                shipment = random.choice(shipments)
            contract = contract_by_id[shipment["contract_id"]]

        weight_kg = D(shipment["weight_kg"]) if shipment else D(random.uniform(50, 600)).quantize(Decimal("0.0001"))
        issue_date = (date(2026, 2, 1) + timedelta(days=random.randint(0, 300))).isoformat()
        pickup_date = shipment["pickup_date"] if shipment else issue_date
        delivery_date = shipment["delivery_date"] if shipment else issue_date
        lane_id = shipment["lane_id"] if shipment else contract["lane_id"]
        pieces = shipment["pieces"] if shipment else random.randint(1, 15)

        expected = compute_expected(contract, weight_kg)

        # ----- Build line items based on error type -----
        line_items = []
        if error_type == "wrong_rate":
            # Bill at a different (wrong) rate per kg
            wrong_rate = D(random.choice(["11.00", "12.50", "14.00"]))
            base = money(weight_kg * wrong_rate)
            line_items = [{
                "description": f"Freight {lane_id}",
                "weight": str(weight_kg),
                "rate": str(wrong_rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(expected["fuel_surcharge"]),
                "line_total": str(base + expected["fuel_surcharge"]),
            }]
            billed_total = money(base + expected["fuel_surcharge"] + expected["accessorial_total"])
            at_risk = money(billed_total - expected["total_expected"])

        elif error_type == "wrong_weight":
            # Bill at a different (wrong) weight
            wrong_weight = weight_kg * D(random.choice(["1.25", "1.5", "0.8"]))
            wrong_weight = money(wrong_weight)
            rate = expected["rate_per_kg"]
            base = money(wrong_weight * rate)
            line_items = [{
                "description": f"Freight {lane_id}",
                "weight": str(wrong_weight),
                "rate": str(rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(expected["fuel_surcharge"]),
                "line_total": str(base + expected["fuel_surcharge"]),
            }]
            billed_total = money(base + expected["fuel_surcharge"] + expected["accessorial_total"])
            at_risk = money(billed_total - expected["total_expected"])

        elif error_type == "unapproved_surcharge":
            rate = expected["rate_per_kg"]
            base = money(weight_kg * rate)
            # Add an unapproved surcharge (MYSTERY_FEE)
            line_items = [{
                "description": f"Freight {lane_id}",
                "weight": str(weight_kg),
                "rate": str(rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(expected["fuel_surcharge"] + D("99.99")),
                "line_total": str(base + expected["fuel_surcharge"] + D("99.99")),
            }]
            billed_total = money(base + expected["fuel_surcharge"] + D("99.99") + expected["accessorial_total"])
            at_risk = money(D("99.99"))

        elif error_type == "miscalculated_surcharge":
            rate = expected["rate_per_kg"]
            base = money(weight_kg * rate)
            # Bill fuel at 15% instead of 8%
            wrong_fuel = money(base * D("0.15"))
            line_items = [{
                "description": f"Freight {lane_id}",
                "weight": str(weight_kg),
                "rate": str(rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(wrong_fuel),
                "line_total": str(base + wrong_fuel),
            }]
            billed_total = money(base + wrong_fuel + expected["accessorial_total"])
            at_risk = money(wrong_fuel - expected["fuel_surcharge"])

        elif error_type == "expired_rate":
            # Shipment outside contract validity but billed at contract rate
            rate = expected["rate_per_kg"]
            base = money(weight_kg * rate)
            line_items = [{
                "description": f"Freight {lane_id} (EXPIRED RATE)",
                "weight": str(weight_kg),
                "rate": str(rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(expected["fuel_surcharge"]),
                "line_total": str(base + expected["fuel_surcharge"]),
            }]
            billed_total = money(base + expected["fuel_surcharge"] + expected["accessorial_total"])
            at_risk = money(billed_total - expected["total_expected"])

        elif error_type == "duplicate_billing":
            rate = expected["rate_per_kg"]
            base = money(weight_kg * rate)
            line_items = [{
                "description": f"Freight {lane_id} (DUPLICATE)",
                "weight": str(weight_kg),
                "rate": str(rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(expected["fuel_surcharge"]),
                "line_total": str(base + expected["fuel_surcharge"]),
            }]
            billed_total = money(base + expected["fuel_surcharge"] + expected["accessorial_total"])
            at_risk = money(billed_total)

        elif error_type == "arithmetic_error":
            rate = expected["rate_per_kg"]
            base = money(weight_kg * rate)
            # Arithmetic error: amount != weight * rate (inflate amount)
            wrong_amount = money(base + D("250.00"))
            line_items = [{
                "description": f"Freight {lane_id}",
                "weight": str(weight_kg),
                "rate": str(rate),
                "amount": str(wrong_amount),  # inconsistent: weight*rate != amount
                "base_amount": str(wrong_amount),
                "surcharge": str(expected["fuel_surcharge"]),
                "line_total": str(wrong_amount + expected["fuel_surcharge"]),
            }]
            billed_total = money(wrong_amount + expected["fuel_surcharge"] + expected["accessorial_total"])
            at_risk = money(D("250.00"))

        else:
            # CORRECT invoice
            rate = expected["rate_per_kg"]
            base = money(weight_kg * rate)
            line_items = [{
                "description": f"Freight {lane_id}",
                "weight": str(weight_kg),
                "rate": str(rate),
                "amount": str(base),
                "base_amount": str(base),
                "surcharge": str(expected["fuel_surcharge"]),
                "line_total": str(base + expected["fuel_surcharge"]),
            }]
            billed_total = money(expected["total_expected"])
            at_risk = Decimal("0")

        fuel_surcharge = expected["fuel_surcharge"]
        accessorial_total = expected["accessorial_total"]

        invoice = {
            "invoice_id": inv_id,
            "invoice_number": inv_number,
            "issue_date": issue_date,
            "contract_id": contract["contract_id"],
            "shipment_id": shipment["shipment_id"] if shipment else None,
            "lane_id": lane_id,
            "origin": shipment["origin"] if shipment else contract["origin"],
            "destination": shipment["destination"] if shipment else contract["destination"],
            "pickup_date": pickup_date,
            "delivery_date": delivery_date,
            "pieces": pieces,
            "currency": contract["currency"],
            "line_items": line_items,
            "fuel_surcharge": str(fuel_surcharge),
            "accessorial_total": str(accessorial_total),
            "total_billed": str(billed_total),
        }

        gt = {
            "invoice_id": inv_id,
            "invoice_number": inv_number,
            "is_correct": error_type is None,
            "error_type": error_type,
            "shipment_id": shipment["shipment_id"] if shipment else None,
            "contract_id": contract["contract_id"],
            "expected_total": str(expected["total_expected"]),
            "billed_total": str(billed_total),
            "at_risk_amount": str(at_risk),
            "expected_rate_per_kg": str(expected["rate_per_kg"]),
            "planted_weight_kg": str(weight_kg),
        }

        invoices.append(invoice)
        gt_invoices.append(gt)

    return invoices, gt_invoices


# ---------------------------------------------------------------------------
# Ground truth
# ---------------------------------------------------------------------------
def write_ground_truth(contracts, shipments, invoices, gt_invoices):
    GROUND_TRUTH.mkdir(parents=True, exist_ok=True)

    manifest = {
        "seed": SEED,
        "num_invoices": len(invoices),
        "num_correct": sum(1 for g in gt_invoices if g["is_correct"]),
        "num_erroneous": sum(1 for g in gt_invoices if not g["is_correct"]),
        "error_type_counts": {
            et: sum(1 for g in gt_invoices if g["error_type"] == et) for et in ERROR_TYPES
        },
        "generated_at": date.today().isoformat(),
        "note": "AUDIT CODE MUST NOT READ THIS FOLDER — ground truth for tests only.",
    }
    with open(GROUND_TRUTH / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    with open(GROUND_TRUTH / "contracts.json", "w") as f:
        json.dump(contracts, f, indent=2)
    with open(GROUND_TRUTH / "shipments.json", "w") as f:
        json.dump(shipments, f, indent=2)
    with open(GROUND_TRUTH / "invoices.json", "w") as f:
        json.dump(gt_invoices, f, indent=2)

    return manifest


# ---------------------------------------------------------------------------
# Seed data (demo data for database loading)
# ---------------------------------------------------------------------------
def generate_seed_data(contracts, shipments, invoices, gt_invoices):
    """Generate demo seed data for initial database population.

    This data is marked as demo/sample data and is intended for
    demonstration and manual testing purposes only. It is derived from
    the synthetic generator output but reformatted for API ingestion.
    """
    SEED_DIR = DATA / "seed"
    SEED_DIR.mkdir(parents=True, exist_ok=True)

    # Use the first contract and first few shipments as demo data
    demo_client = {
        "client_id": "demo-client-001",
        "name": "Demo Freight Co.",
        "slug": "demo-freight",
        "contact_email": "admin@demo-freight.example.com",
        "is_active": True,
    }

    demo_user = {
        "user_id": "demo-admin-001",
        "client_id": "demo-client-001",
        "email": "admin@demo-freight.example.com",
        "role": "admin",
        "is_active": True,
    }

    # Demo agreements from first 2 contracts
    demo_agreements = []
    for c in contracts[:2]:
        demo_agreements.append({
            "agreement_id": f"demo-{c['contract_id'].lower()}",
            "client_id": "demo-client-001",
            "contract_id": c["contract_id"],
            "carrier": c["carrier"],
            "lane_id": c["lane_id"],
            "status": "confirmed",
            "effective_from": c["valid_from"],
            "effective_to": c["valid_to"],
            "notes": "Demo rate agreement — sample data",
        })

    # Demo shipments (first 10)
    demo_shipments = []
    for s in shipments[:10]:
        demo_shipments.append({
            "shipment_id": f"demo-{s['shipment_id'].lower()}",
            "client_id": "demo-client-001",
            "contract_id": s["contract_id"],
            "lane_id": s["lane_id"],
            "weight_kg": s["weight_kg"],
            "pieces": s["pieces"],
            "pickup_date": s["pickup_date"],
            "delivery_date": s["delivery_date"],
            "currency": s["currency"],
            "status": "delivered",
            "notes": "Demo shipment — sample data",
        })

    # Demo invoices (first 10, mix of correct and erroneous)
    demo_invoices = []
    for inv, gt in zip(invoices[:10], gt_invoices[:10]):
        demo_invoices.append({
            "invoice_id": f"demo-{inv['invoice_id'].lower()}",
            "client_id": "demo-client-001",
            "invoice_number": inv["invoice_number"],
            "shipment_id": f"demo-{inv['shipment_id'].lower()}" if inv["shipment_id"] else None,
            "contract_id": inv["contract_id"],
            "issue_date": inv["issue_date"],
            "currency": inv["currency"],
            "total_billed": inv["total_billed"],
            "status": "uploaded",
            "is_erroneous": gt["error_type"] is not None,
            "error_type": gt["error_type"],
            "at_risk_amount": gt["at_risk_amount"],
            "notes": "Demo invoice — sample data",
        })

    seed_data = {
        "client": demo_client,
        "user": demo_user,
        "agreements": demo_agreements,
        "shipments": demo_shipments,
        "invoices": demo_invoices,
        "note": "DEMO DATA — sample data for demonstration and manual testing only. Not production data.",
        "generated_from": "synthetic generator seed 20260101",
    }

    with open(SEED_DIR / "seed_data.json", "w") as f:
        json.dump(seed_data, f, indent=2)

    return seed_data


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    SYNTHETIC.mkdir(parents=True, exist_ok=True)
    (SYNTHETIC / "contracts").mkdir(parents=True, exist_ok=True)
    (SYNTHETIC / "invoices").mkdir(parents=True, exist_ok=True)

    contracts = build_contracts()
    shipments = build_shipments(contracts)
    write_shipments_csv(shipments)

    # Contract PDFs
    for contract in contracts:
        path = SYNTHETIC / "contracts" / f"{contract['contract_id']}.pdf"
        c = canvas.Canvas(str(path), pagesize=letter)
        draw_contract_pdf(c, contract)
        c.save()

    # Invoices
    invoices, gt_invoices = build_invoices(contracts, shipments)

    # Layout/scanned/rotated variant assignment
    n_scanned = int(len(invoices) * 0.20)   # ~20% scanned-looking
    n_rotated = int(len(invoices) * 0.10)   # ~10% rotated
    variants = ["scanned"] * n_scanned + ["rotated"] * n_rotated + ["clean"] * (len(invoices) - n_scanned - n_rotated)
    random.shuffle(variants)

    for invoice, variant in zip(invoices, variants):
        path = SYNTHETIC / "invoices" / f"{invoice['invoice_id']}.pdf"
        render_invoice_pdf(path, invoice, variant)

    # Ground truth (audit system NEVER reads)
    manifest = write_ground_truth(contracts, shipments, invoices, gt_invoices)

    # Seed data (demo data for database loading)
    seed_data = generate_seed_data(contracts, shipments, invoices, gt_invoices)

    print(f"Generated {len(invoices)} invoices ({manifest['num_correct']} correct, {manifest['num_erroneous']} erroneous)")
    print(f"Error types: {manifest['error_type_counts']}")
    print(f"Contracts: {len(contracts)}, Shipments: {len(shipments)}")
    print(f"Output: {SYNTHETIC}")
    print(f"Ground truth: {GROUND_TRUTH}")
    print(f"Seed data: {DATA / 'seed' / 'seed_data.json'}")


if __name__ == "__main__":
    main()
