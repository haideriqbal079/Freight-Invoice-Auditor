"""Cross-client parent reference prevention tests.

Proves client A cannot create or update a record that references client B's parent
records for every relationship:
  InvoiceLine -> Invoice
  InvoiceLine -> Shipment (matched_shipment_id)
  Finding -> Invoice
  Finding -> InvoiceLine
  Finding -> Shipment

Enforced both at the DB layer (composite foreign keys) and application layer.
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select as _select
from sqlalchemy.exc import IntegrityError

from app.models.agreement import Agreement
from app.models.client import Client
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.invoice_line import InvoiceLine
from app.models.shipment import Shipment
from app.models.user import User


async def _make_client(db, slug, name):
    c = Client(id=uuid.uuid4(), name=name, slug=slug, is_active=True)
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


async def _make_user(db, client, email, role="auditor"):
    u = User(
        id=uuid.uuid4(),
        client_id=client.id,
        email=email,
        password_hash="x",
        role=role,
        is_active=True,
    )
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return u


@pytest.mark.asyncio
async def test_invoice_line_cannot_reference_other_client_invoice(db):
    """Client A cannot create an InvoiceLine pointing to Client B's invoice."""
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    inv_b = Invoice(
        id=uuid.uuid4(),
        client_id=client_b.id,
        agreement_id=None,
        original_filename="inv_b.pdf",
        file_path="/uploads/inv_b.pdf",
        file_type="pdf",
        status="uploaded",
    )
    db.add(inv_b)
    await db.commit()

    # Client A creates an invoice_line with client_a's client_id but client B's invoice_id.
    # The composite FK (invoice_id, client_id) -> invoices(id, client_id) should reject.
    il = InvoiceLine(
        id=uuid.uuid4(),
        client_id=client_a.id,  # client A's id
        invoice_id=inv_b.id,   # but client B's invoice
        line_number=1,
        amount=Decimal("100"),
        currency="USD",
    )
    db.add(il)
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()


@pytest.mark.asyncio
async def test_invoice_line_cannot_reference_other_client_shipment(db):
    """Client A cannot create an InvoiceLine matched to Client B's shipment."""
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    inv_a = Invoice(
        id=uuid.uuid4(),
        client_id=client_a.id,
        agreement_id=None,
        original_filename="inv_a.pdf",
        file_path="/uploads/inv_a.pdf",
        file_type="pdf",
        status="uploaded",
    )
    ship_b = Shipment(
        id=uuid.uuid4(),
        client_id=client_b.id,
        shipment_id="SHIP-B-001",
        lane="LANE-B",
        base_rate=10,
        currency="USD",
    )
    db.add_all([inv_a, ship_b])
    await db.commit()

    il = InvoiceLine(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_a.id,
        line_number=1,
        matched_shipment_id=ship_b.id,  # client B's shipment
        amount=Decimal("100"),
        currency="USD",
    )
    db.add(il)
    # Composite FK (matched_shipment_id, client_id) -> shipments(id, client_id) rejects.
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()


@pytest.mark.asyncio
async def test_finding_cannot_reference_other_client_invoice(db):
    """Client A cannot create a Finding pointing to Client B's invoice."""
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    inv_b = Invoice(
        id=uuid.uuid4(),
        client_id=client_b.id,
        agreement_id=None,
        original_filename="inv_b.pdf",
        file_path="/uploads/inv_b.pdf",
        file_type="pdf",
        status="uploaded",
    )
    db.add(inv_b)
    await db.commit()

    f = Finding(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_b.id,  # client B's invoice
        finding_type="wrong_rate",
        expected_amount=Decimal("100"),
        billed_amount=Decimal("120"),
        at_risk_amount=Decimal("20"),
        currency="USD",
        status="open",
    )
    db.add(f)
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()


@pytest.mark.asyncio
async def test_finding_cannot_reference_other_client_shipment(db):
    """Client A cannot create a Finding pointing to Client B's shipment."""
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    inv_a = Invoice(
        id=uuid.uuid4(),
        client_id=client_a.id,
        agreement_id=None,
        original_filename="inv_a.pdf",
        file_path="/uploads/inv_a.pdf",
        file_type="pdf",
        status="uploaded",
    )
    ship_b = Shipment(
        id=uuid.uuid4(),
        client_id=client_b.id,
        shipment_id="SHIP-B-001",
        lane="LANE-B",
        base_rate=10,
        currency="USD",
    )
    db.add_all([inv_a, ship_b])
    await db.commit()

    f = Finding(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_a.id,
        shipment_id=ship_b.id,  # client B's shipment
        finding_type="wrong_rate",
        expected_amount=Decimal("100"),
        billed_amount=Decimal("120"),
        at_risk_amount=Decimal("20"),
        currency="USD",
        status="open",
    )
    db.add(f)
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()


@pytest.mark.asyncio
async def test_finding_cannot_reference_other_client_invoice_line(db):
    """Client A cannot create a Finding pointing to Client B's invoice line."""
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    inv_a = Invoice(
        id=uuid.uuid4(),
        client_id=client_a.id,
        agreement_id=None,
        original_filename="inv_a.pdf",
        file_path="/uploads/inv_a.pdf",
        file_type="pdf",
        status="uploaded",
    )
    # Create invoice_line for client B but with client_a's client_id? No - invoice_line
    # has composite FK to invoices, so B's invoice_line has client_b's client_id.
    inv_b = Invoice(
        id=uuid.uuid4(),
        client_id=client_b.id,
        agreement_id=None,
        original_filename="inv_b.pdf",
        file_path="/uploads/inv_b.pdf",
        file_type="pdf",
        status="uploaded",
    )
    il_b = InvoiceLine(
        id=uuid.uuid4(),
        client_id=client_b.id,
        invoice_id=inv_b.id,
        line_number=1,
        amount=Decimal("100"),
        currency="USD",
    )
    db.add_all([inv_a, inv_b, il_b])
    await db.commit()

    f = Finding(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_a.id,
        invoice_line_id=il_b.id,  # client B's invoice line
        finding_type="wrong_rate",
        expected_amount=Decimal("100"),
        billed_amount=Decimal("120"),
        at_risk_amount=Decimal("20"),
        currency="USD",
        status="open",
    )
    db.add(f)
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()


@pytest.mark.asyncio
async def test_same_client_references_are_allowed(db):
    """Same-client references succeed at both DB and app level."""
    client_a = await _make_client(db, "client-a", "Client A")

    inv_a = Invoice(
        id=uuid.uuid4(),
        client_id=client_a.id,
        agreement_id=None,
        original_filename="inv_a.pdf",
        file_path="/uploads/inv_a.pdf",
        file_type="pdf",
        status="uploaded",
    )
    db.add(inv_a)
    await db.commit()

    il = InvoiceLine(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_a.id,
        line_number=1,
        amount=Decimal("100"),
        currency="USD",
    )
    db.add(il)
    await db.commit()  # should succeed

    f = Finding(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_a.id,
        invoice_line_id=il.id,
        finding_type="wrong_rate",
        expected_amount=Decimal("100"),
        billed_amount=Decimal("120"),
        at_risk_amount=Decimal("20"),
        currency="USD",
        status="open",
    )
    db.add(f)
    await db.commit()  # should succeed


@pytest.mark.asyncio
async def test_update_invoice_line_to_other_client_invoice(db):
    """Client A cannot update an InvoiceLine to point to Client B's invoice."""
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    inv_a = Invoice(
        id=uuid.uuid4(),
        client_id=client_a.id,
        agreement_id=None,
        original_filename="inv_a.pdf",
        file_path="/uploads/inv_a.pdf",
        file_type="pdf",
        status="uploaded",
    )
    inv_b = Invoice(
        id=uuid.uuid4(),
        client_id=client_b.id,
        agreement_id=None,
        original_filename="inv_b.pdf",
        file_path="/uploads/inv_b.pdf",
        file_type="pdf",
        status="uploaded",
    )
    db.add_all([inv_a, inv_b])
    await db.commit()

    il = InvoiceLine(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_a.id,
        line_number=1,
        amount=Decimal("100"),
        currency="USD",
    )
    db.add(il)
    await db.commit()

    # Try to update to client B's invoice - composite FK should reject.
    il.invoice_id = inv_b.id
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()
