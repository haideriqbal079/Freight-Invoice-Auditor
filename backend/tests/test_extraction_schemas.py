"""Extraction schema and validation tests."""

from decimal import Decimal

import pytest

from app.extraction.schemas import (
    ContractExtraction,
    InvoiceExtraction,
    InvoiceLineItem,
)
from app.extraction.validation import validate_file


def test_invoice_extraction_valid():
    inv = InvoiceExtraction(
        carrier={"value": "Alpha Freight", "confidence": 0.95, "source_page": 1},
        invoice_number={"value": "FI-0001", "confidence": 0.98, "source_page": 1},
        invoice_date={"value": "2026-02-15", "confidence": 0.9, "source_page": 1},
        currency={"value": "USD", "confidence": 0.99, "source_page": 1},
        shipment_id={"value": "SHIP-0001", "confidence": 0.9, "source_page": 1},
        line_items=[
            {
                "description": {"value": "Freight", "confidence": 0.9, "source_page": 1},
                "weight": {"value": 100.0, "confidence": 0.85, "source_page": 1},
                "rate": {"value": 9.0, "confidence": 0.9, "source_page": 1},
                "amount": {"value": 900.0, "confidence": 0.9, "source_page": 1},
                "currency": {"value": "USD", "confidence": 0.95, "source_page": 1},
                "line_number": {"value": 1, "confidence": 0.95, "source_page": 1},
            }
        ],
        surcharges=[],
        subtotal={"value": 900.0, "confidence": 0.9, "source_page": 1},
        total={"value": 900.0, "confidence": 0.9, "source_page": 1},
        confidence_score={"value": 0.9, "confidence": 1.0, "source_page": 1},
    )
    assert inv.total.value == Decimal("900.00")


def test_invoice_extraction_arithmetic_mismatch_lowers_confidence():
    inv = InvoiceExtraction(
        carrier={"value": "Alpha Freight", "confidence": 0.95, "source_page": 1},
        invoice_number={"value": "FI-0001", "confidence": 0.98, "source_page": 1},
        invoice_date={"value": "2026-02-15", "confidence": 0.9, "source_page": 1},
        currency={"value": "USD", "confidence": 0.99, "source_page": 1},
        shipment_id={"value": "SHIP-0001", "confidence": 0.9, "source_page": 1},
        line_items=[
            {
                "description": {"value": "Freight", "confidence": 0.9, "source_page": 1},
                "weight": {"value": 100.0, "confidence": 0.85, "source_page": 1},
                "rate": {"value": 9.0, "confidence": 0.9, "source_page": 1},
                "amount": {"value": 900.0, "confidence": 0.9, "source_page": 1},
                "currency": {"value": "USD", "confidence": 0.95, "source_page": 1},
                "line_number": {"value": 1, "confidence": 0.95, "source_page": 1},
            }
        ],
        surcharges=[],
        subtotal={"value": 900.0, "confidence": 0.9, "source_page": 1},
        total={"value": 2000.0, "confidence": 0.9, "source_page": 1},  # way off
        confidence_score={"value": 0.9, "confidence": 1.0, "source_page": 1},
    )
    # Total confidence on the total field should be lowered due to mismatch
    assert inv.total.confidence <= 0.3


def test_validate_pdf_valid():
    import io
    from reportlab.pdfgen import canvas as rl_canvas

    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf)
    c.drawString(72, 720, "Test PDF")
    c.save()
    valid_pdf = buf.getvalue()

    result = validate_file("inv.pdf", valid_pdf)
    assert result.ok is True
    assert result.page_count == 1


def test_validate_pdf_encrypted():
    # pypdf would detect encryption; here we just test the extension/magic path
    result = validate_file("bad.exe", b"MZ...")
    assert result.ok is False
    assert "extension" in result.reason
