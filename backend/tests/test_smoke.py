"""End-to-end smoke test: invite registration, login, authenticated me, health."""

import pytest
from sqlalchemy import select as _select

from app.models.client import Client
from app.models.invite_token import InviteToken
from app.models.user import User
from app.repositories.invite_token import InviteTokenRepository


@pytest.mark.asyncio
async def test_health(async_client):
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_invite_only_registration(async_client, db, client, admin_user):
    """Registration requires a valid invite token bound to the client and email."""
    invite_repo = InviteTokenRepository(db, client_id=client.id)

    # No token → 422 (missing required field).
    resp = await async_client.post(
        "/auth/register",
        json={"email": "nobody@acme.com", "password": "Secret123456"},
    )
    assert resp.status_code == 422, resp.text

    # Admin creates an invite for a specific email.
    invite = await invite_repo.create_invite(
        email="newuser@acme.com", created_by_user_id=admin_user.id
    )
    raw_token = getattr(invite, "raw_token", None)
    assert raw_token is not None

    # Wrong email → 400.
    resp = await async_client.post(
        "/auth/register",
        json={"email": "wrong@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp.status_code == 400, resp.text

    # Valid token → 201, user bound to invite's client.
    resp = await async_client.post(
        "/auth/register",
        json={"email": "newuser@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["email"] == "newuser@acme.com"
    assert data["client_id"] == str(client.id)
    assert data["role"] == "auditor"

    # Reused token → 400 (single-use).
    resp = await async_client.post(
        "/auth/register",
        json={"email": "newuser@acme.com", "password": "Secret123456", "token": raw_token},
    )
    assert resp.status_code == 400, resp.text

    # User is now in client_a (not some other client).
    result = await db.execute(_select(User).where(User.email == "newuser@acme.com"))
    user = result.scalar_one()
    assert user.client_id == client.id


@pytest.mark.asyncio
async def test_auth_flow(async_client, client, auditor_user):
    # Login
    resp = await async_client.post(
        "/auth/token",
        json={"email": "auditor@testclient.com", "password": "secret123"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    assert token

    # Authenticated me
    resp = await async_client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, resp.text
    me = resp.json()
    assert me["email"] == "auditor@testclient.com"
    assert me["role"] == "auditor"
    assert me["client_id"] == str(client.id)

    # Wrong password fails
    resp = await async_client.post(
        "/auth/token",
        json={"email": "auditor@testclient.com", "password": "wrong"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_auth_flow(async_client, client, auditor_user):
    # Login
    resp = await async_client.post(
        "/auth/token",
        json={"email": "auditor@testclient.com", "password": "secret123"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    assert token

    # Authenticated me
    resp = await async_client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, resp.text
    me = resp.json()
    assert me["email"] == "auditor@testclient.com"
    assert me["role"] == "auditor"
    assert me["client_id"] == str(client.id)

    # Wrong password fails
    resp = await async_client.post(
        "/auth/token",
        json={"email": "auditor@testclient.com", "password": "wrong"},
    )
    assert resp.status_code == 401
