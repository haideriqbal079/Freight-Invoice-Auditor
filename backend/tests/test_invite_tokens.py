"""Invite-only registration tests.

Covers: bootstrap (first client + first admin), invite creation by admin,
registration with valid/missing/expired/reused/wrong-email invite tokens.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.dependencies import get_db
from app.core.security import hash_password
from app.main import app
from app.models.client import Client
from app.models.invite_token import InviteToken
from app.models.user import User


async def _auth_headers(db, user):
    """Return Bearer token headers for a user (login via direct token creation)."""
    from app.core.security import create_access_token

    token = create_access_token(data={"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_bootstrap_creates_first_client_and_admin(db, async_client):
    """Bootstrap creates a client and its first admin user."""
    resp = await async_client.post(
        "/auth/bootstrap",
        json={
            "client_name": "Acme Corp",
            "client_slug": "acme",
            "admin_email": "admin@acme.com",
            "admin_password": "Secret123456",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["email"] == "admin@acme.com"
    assert data["role"] == "admin"

    # Verify the client exists.
    result = await db.execute(
        "SELECT id, name, slug FROM clients WHERE slug = 'acme'"
    ) if False else None
    from sqlalchemy import select as _select

    result = await db.execute(_select(Client).where(Client.slug == "acme"))
    client = result.scalar_one()
    assert client.name == "Acme Corp"
    assert client.is_active is True


@pytest.mark.asyncio
async def test_bootstrap_cannot_run_twice(db, async_client, client):
    """Bootstrap returns 409 when a client already exists."""
    resp = await async_client.post(
        "/auth/bootstrap",
        json={
            "client_name": "Second",
            "client_slug": "second",
            "admin_email": "admin@second.com",
            "admin_password": "Secret123456",
        },
    )
    assert resp.status_code == 409, resp.text


@pytest.mark.asyncio
async def test_admin_can_create_invite(db, async_client, client, admin_user):
    """An admin can create a single-use invite token for their client."""
    headers = await _auth_headers(db, admin_user)
    resp = await async_client.post(
        "/auth/invites",
        json={"email": "newuser@acme.com", "expires_in_hours": 24},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["email"] == "newuser@acme.com"
    assert data["client_id"] == str(client.id)
    assert data["raw_token"] is not None  # plaintext returned once
    assert data["used_at"] is None


@pytest.mark.asyncio
async def test_non_admin_cannot_create_invite(db, async_client, client, auditor_user):
    """A non-admin auditor cannot create invite tokens."""
    headers = await _auth_headers(db, auditor_user)
    resp = await async_client.post(
        "/auth/invites",
        json={"email": "newuser@acme.com"},
        headers=headers,
    )
    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_register_with_valid_invite(db, async_client, client, admin_user):
    """A valid invite token registers a user in the invite's client."""
    # Admin creates an invite.
    invite_repo = __import__(
        "app.repositories.invite_token", fromlist=["InviteTokenRepository"]
    ).InviteTokenRepository(db, client_id=client.id)
    invite = await invite_repo.create_invite(
        email="newuser@acme.com", created_by_user_id=admin_user.id
    )
    raw_token = getattr(invite, "raw_token", None)
    assert raw_token is not None

    # Register with the token.
    resp = await async_client.post(
        "/auth/register",
        json={"email": "newuser@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["email"] == "newuser@acme.com"
    assert data["client_id"] == str(client.id)
    assert data["role"] == "auditor"


@pytest.mark.asyncio
async def test_register_missing_token(db, async_client):
    """Registration without a token fails."""
    resp = await async_client.post(
        "/auth/register",
        json={"email": "nobody@acme.com", "password": "Secret123456"},
    )
    assert resp.status_code == 422, resp.text  # missing required field


@pytest.mark.asyncio
async def test_register_wrong_token(db, async_client, client, admin_user):
    """Registration with a wrong token fails."""
    invite_repo = __import__(
        "app.repositories.invite_token", fromlist=["InviteTokenRepository"]
    ).InviteTokenRepository(db, client_id=client.id)
    await invite_repo.create_invite(email="newuser@acme.com", created_by_user_id=admin_user.id)

    resp = await async_client.post(
        "/auth/register",
        json={"email": "newuser@acme.com", "password": "Secret123456", "token": "wrong-token"},
    )
    assert resp.status_code == 400, resp.text


@pytest.mark.asyncio
async def test_register_expired_invite(db, async_client, client, admin_user):
    """Registration with an expired invite fails."""
    from datetime import datetime, timedelta, timezone

    invite = InviteToken(
        id=uuid.uuid4(),
        client_id=client.id,
        email="expired@acme.com",
        token_hash="expired-hash",
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        created_by_user_id=admin_user.id,
    )
    db.add(invite)
    await db.commit()

    # Monkey-patch verify to accept our fake hash so we reach expiry check.
    from app.models.invite_token import InviteToken as IT

    orig_verify = IT.verify_token
    IT.verify_token = staticmethod(lambda raw, h: h == "expired-hash")
    try:
        resp = await async_client.post(
            "/auth/register",
            json={"email": "expired@acme.com", "password": "Secret123456", "token": "anything"},
        )
    finally:
        IT.verify_token = orig_verify

    assert resp.status_code == 400, resp.text


@pytest.mark.asyncio
async def test_register_reused_invite(db, async_client, client, admin_user):
    """Registration with an already-used invite fails (single-use)."""
    invite_repo = __import__(
        "app.repositories.invite_token", fromlist=["InviteTokenRepository"]
    ).InviteTokenRepository(db, client_id=client.id)
    invite = await invite_repo.create_invite(
        email="reuse@acme.com", created_by_user_id=admin_user.id
    )
    raw_token = getattr(invite, "raw_token", None)

    # First use succeeds.
    resp1 = await async_client.post(
        "/auth/register",
        json={"email": "reuse@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp1.status_code == 201, resp1.text

    # Second use fails.
    resp2 = await async_client.post(
        "/auth/register",
        json={"email": "reuse@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp2.status_code == 400, resp2.text


@pytest.mark.asyncio
async def test_register_wrong_email_invite(db, async_client, client, admin_user):
    """Registration with an email that doesn't match the invite fails."""
    invite_repo = __import__(
        "app.repositories.invite_token", fromlist=["InviteTokenRepository"]
    ).InviteTokenRepository(db, client_id=client.id)
    invite = await invite_repo.create_invite(
        email="invited@acme.com", created_by_user_id=admin_user.id
    )
    raw_token = getattr(invite, "raw_token", None)

    resp = await async_client.post(
        "/auth/register",
        json={"email": "different@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp.status_code == 400, resp.text
