"""Model CRUD and per-client data isolation tests."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.agreement import Agreement
from app.models.client import Client
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.invoice_line import InvoiceLine
from app.models.shipment import Shipment
from app.models.user import User


@pytest.mark.asyncio
async def test_client_crud(db):
    c = Client(id=uuid.uuid4(), name="Acme", slug="acme", is_active=True)
    db.add(c)
    await db.commit()
    await db.refresh(c)

    result = await db.execute(select(Client).where(Client.slug == "acme"))
    fetched = result.scalar_one()
    assert fetched.name == "Acme"
    assert fetched.is_active is True


@pytest.mark.asyncio
async def test_user_email_unique_per_client(db, client):
    from app.models.user import User

    u1 = User(
        id=uuid.uuid4(), client_id=client.id, email="a@test.com",
        password_hash="x", role="auditor", is_active=True,
    )
    u2 = User(
        id=uuid.uuid4(), client_id=client.id, email="a@test.com",
        password_hash="x", role="auditor", is_active=True,
    )
    db.add(u1)
    await db.commit()
    db.add(u2)
    with pytest.raises(Exception):
        await db.commit()


@pytest.mark.asyncio
async def test_client_isolation_shipment(db, client):
    # Create a second client
    c2 = Client(id=uuid.uuid4(), name="Other", slug="other", is_active=True)
    db.add(c2)
    await db.commit()

    s = Shipment(
        id=uuid.uuid4(),
        client_id=client.id,
        agreement_id=None,
        shipment_id="SHIP-001",
        lane="LANE-A",
        origin="NYC",
        destination="LON",
        weight=Decimal("1000"),
        weight_unit="kg",
        base_rate=Decimal("10.50"),
        currency="USD",
        total_expected=Decimal("10500.00"),
    )
    db.add(s)
    await db.commit()

    # Query scoped to client.id should find it
    result = await db.execute(
        select(Shipment).where(Shipment.client_id == client.id, Shipment.shipment_id == "SHIP-001")
    )
    assert result.scalar_one() is not None

    # Query scoped to c2 should NOT find it
    result = await db.execute(
        select(Shipment).where(Shipment.client_id == c2.id, Shipment.shipment_id == "SHIP-001")
    )
    assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_agreement_and_invoice_link(db, client):
    a = Agreement(
        id=uuid.uuid4(),
        client_id=client.id,
        original_filename="rate_card.pdf",
        file_path="/uploads/rate_card.pdf",
        status="pending_review",
        parsed_rules={"currency": "USD"},
    )
    db.add(a)
    await db.commit()

    inv = Invoice(
        id=uuid.uuid4(),
        client_id=client.id,
        agreement_id=a.id,
        original_filename="inv.pdf",
        file_path="/uploads/inv.pdf",
        file_type="pdf",
        status="uploaded",
        confidence_score=Decimal("0.95"),
    )
    db.add(inv)
    await db.commit()
    await db.refresh(inv)

    assert inv.agreement_id == a.id
    assert inv.confidence_score == Decimal("0.95")


@pytest.mark.asyncio
async def test_finding_amounts_decimal(db, client, admin_user):
    inv = Invoice(
        id=uuid.uuid4(),
        client_id=client.id,
        agreement_id=None,
        original_filename="inv.pdf",
        file_path="/uploads/inv.pdf",
        file_type="pdf",
        status="uploaded",
    )
    db.add(inv)
    await db.commit()

    f = Finding(
        id=uuid.uuid4(),
        client_id=client.id,
        invoice_id=inv.id,
        finding_type="wrong_rate",
        severity="high",
        expected_amount=Decimal("1000.00"),
        billed_amount=Decimal("1200.00"),
        at_risk_amount=Decimal("200.00"),
        currency="USD",
        explanation="Rate mismatch on lane",
        status="open",
    )
    db.add(f)
    await db.commit()
    await db.refresh(f)

    assert f.at_risk_amount == Decimal("200.00")
    assert f.status == "open"
    # deterministic decimal arithmetic
    assert f.billed_amount - f.expected_amount == Decimal("200.00")


@pytest.mark.asyncio
async def test_audit_log(db, client, admin_user):
    from app.models.audit_log import AuditLog

    al = AuditLog(
        id=uuid.uuid4(),
        client_id=client.id,
        user_id=admin_user.id,
        action="agreement.confirmed",
        entity_type="agreement",
        entity_id=uuid.uuid4(),
        new_value={"status": "confirmed"},
    )
    db.add(al)
    await db.commit()
    assert al.action == "agreement.confirmed"
    assert al.new_value == {"status": "confirmed"}
