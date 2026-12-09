"""Per-client data isolation tests.

Proves that client A cannot read, update, delete, or link to client B's records
through the repositories (and therefore through the API layer, which scopes by
the authenticated user's client_id).
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.agreement import Agreement
from app.models.client import Client
from app.models.finding import Finding
from app.models.invoice import Invoice
from app.models.shipment import Shipment
from app.models.user import User
from app.repositories.base import BaseRepository
from app.repositories.user import UserRepository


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
async def test_repository_scoped_to_client_cannot_read_other_client_records(db):
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    # Client A creates a shipment.
    s_a = Shipment(
        id=uuid.uuid4(),
        client_id=client_a.id,
        shipment_id="SHIP-A-001",
        lane="LANE-A",
        base_rate=10,
        currency="USD",
    )
    # Client B creates a shipment.
    s_b = Shipment(
        id=uuid.uuid4(),
        client_id=client_b.id,
        shipment_id="SHIP-B-001",
        lane="LANE-B",
        base_rate=20,
        currency="USD",
    )
    db.add_all([s_a, s_b])
    await db.commit()

    # Repository for client A.
    repo_a = BaseRepository(db, Shipment, client_id=client_a.id)
    # Repository for client B.
    repo_b = BaseRepository(db, Shipment, client_id=client_b.id)

    # Client A can read its own shipment.
    got_a = await repo_a.get(s_a.id)
    assert got_a is not None
    assert got_a.shipment_id == "SHIP-A-001"

    # Client A CANNOT read client B's shipment by id.
    got_b_from_a = await repo_a.get(s_b.id)
    assert got_b_from_a is None, "Client A must not read Client B's shipment"

    # Client A's get_multi must not include client B's records.
    all_a = await repo_a.get_multi()
    assert all(s.client_id == client_a.id for s in all_a)
    assert not any(s.id == s_b.id for s in all_a)

    # Client B can read its own shipment.
    got_b = await repo_b.get(s_b.id)
    assert got_b is not None


@pytest.mark.asyncio
async def test_repository_scoped_to_client_cannot_update_other_client_records(db):
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    s_b = Shipment(
        id=uuid.uuid4(),
        client_id=client_b.id,
        shipment_id="SHIP-B-001",
        lane="LANE-B",
        base_rate=20,
        currency="USD",
    )
    db.add(s_b)
    await db.commit()

    repo_a = BaseRepository(db, Shipment, client_id=client_a.id)

    # Updating client B's record through client A's repo should not find it.
    updated = await repo_a.update(s_b, {"lane": "TAMPERED"})
    assert updated is None, "Client A must not update Client B's shipment"


@pytest.mark.asyncio
async def test_repository_scoped_to_client_cannot_delete_other_client_records(db):
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    s_b = Shipment(
        id=uuid.uuid4(),
        client_id=client_b.id,
        shipment_id="SHIP-B-001",
        lane="LANE-B",
        base_rate=20,
        currency="USD",
    )
    db.add(s_b)
    await db.commit()

    repo_a = BaseRepository(db, Shipment, client_id=client_a.id)

    await repo_a.delete(s_b.id)

    # Client B's shipment must still exist.
    result = await db.execute(select(Shipment).where(Shipment.id == s_b.id))
    assert result.scalar_one() is not None, "Client A must not delete Client B's shipment"


@pytest.mark.asyncio
async def test_repository_create_always_uses_scoped_client_id(db):
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    # Even if the caller supplies client_b's id in the input dict, the scoped
    # repository must overwrite it with client_a's id.
    repo_a = BaseRepository(db, Shipment, client_id=client_a.id)
    created = await repo_a.create(
        {
            "shipment_id": "SHIP-TAMPER",
            "lane": "LANE-X",
            "client_id": client_b.id,  # malicious override attempt
            "base_rate": 999,
            "currency": "USD",
        }
    )
    await db.refresh(created)
    assert created.client_id == client_a.id, "Create must enforce the scoped client_id"
    assert created.client_id != client_b.id

    # The record must be queryable by client A and not by client B.
    result_a = await db.execute(
        select(Shipment).where(Shipment.client_id == client_a.id, Shipment.shipment_id == "SHIP-TAMPER")
    )
    assert result_a.scalar_one() is not None

    result_b = await db.execute(
        select(Shipment).where(Shipment.client_id == client_b.id, Shipment.shipment_id == "SHIP-TAMPER")
    )
    assert result_b.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_finding_cannot_link_to_other_client_invoice(db):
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

    # Client A creates a finding but tries to reference client B's invoice.
    f = Finding(
        id=uuid.uuid4(),
        client_id=client_a.id,
        invoice_id=inv_b.id,  # cross-client link attempt
        finding_type="wrong_rate",
        expected_amount=100,
        billed_amount=120,
        at_risk_amount=20,
        currency="USD",
        status="open",
    )
    db.add(f)
    # Composite FK (invoice_id, client_id) -> invoices(id, client_id) rejects.
    with pytest.raises((IntegrityError, Exception)):
        await db.commit()


@pytest.mark.asyncio
async def test_user_bound_to_single_client(db):
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    u_a = await _make_user(db, client_a, "a@client-a.com")
    u_b = await _make_user(db, client_b, "b@client-b.com")

    assert u_a.client_id == client_a.id
    assert u_b.client_id == client_b.id
    assert u_a.client_id != u_b.client_id

    # User A's repository cannot see user B.
    repo_a = UserRepository(db, client_id=client_a.id)
    assert await repo_a.get(u_b.id) is None
    assert await repo_a.get_by_email("b@client-b.com") is None


@pytest.mark.asyncio
async def test_registration_email_unique_per_client(db):
    client_a = await _make_client(db, "client-a", "Client A")
    client_b = await _make_client(db, "client-b", "Client B")

    # Same email may exist in two different clients (isolated).
    u_a = User(
        id=uuid.uuid4(),
        client_id=client_a.id,
        email="shared@example.com",
        password_hash="x",
        role="auditor",
        is_active=True,
    )
    u_b = User(
        id=uuid.uuid4(),
        client_id=client_b.id,
        email="shared@example.com",
        password_hash="x",
        role="auditor",
        is_active=True,
    )
    db.add_all([u_a, u_b])
    await db.commit()
    assert u_a.id != u_b.id
