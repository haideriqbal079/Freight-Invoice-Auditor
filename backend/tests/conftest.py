"""Pytest configuration — async test DB with per-client fixtures.

Works against both SQLite (aiosqlite) and PostgreSQL (asyncpg).
Schema is created/dropped per test using a sync engine (psycopg2) to avoid
asyncpg `run_sync` connection corruption. Tests use an async session inside
a transaction that is rolled back at teardown.
"""

import os
import asyncio
import uuid

# Provide required settings defaults before the app imports pydantic-settings.
os.environ.setdefault("SECRET_KEY", "test-secret-key-do-not-use-in-production")
os.environ.setdefault("POSTGRES_PASSWORD", "test-password")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("TEST_DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEBUG", "true")


import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text, create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.main import app
from app.core.security import hash_password

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "sqlite+aiosqlite:///./test_fia.db")
SYNC_TEST_URL = TEST_DATABASE_URL.replace("+asyncpg", "+psycopg2").replace("+aiosqlite", "")


@pytest.fixture
async def engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    yield engine
    await engine.dispose()


@pytest.fixture
def sync_engine():
    """Sync engine (psycopg2) used only for schema DDL per test."""
    eng = create_engine(SYNC_TEST_URL, echo=False)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
async def db(engine, sync_engine):
    """Each test gets a fresh schema (from sync_engine) and an async session
    inside a rolled-back transaction."""
    connection = await engine.connect()
    transaction = await connection.begin()
    session = AsyncSession(bind=connection, expire_on_commit=False)

    async def commit_flush_only():
        await session.flush()

    session.commit = commit_flush_only  # type: ignore[method-assign]

    try:
        yield session
    finally:
        await session.close()
        await transaction.rollback()
        await connection.close()


@pytest.fixture
async def client(db: AsyncSession):
    from app.models.client import Client

    c = Client(id=uuid.uuid4(), name="Test Client", slug="test-client", is_active=True)
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


@pytest.fixture
async def admin_user(db: AsyncSession, client):
    from app.models.user import User

    u = User(
        id=uuid.uuid4(),
        client_id=client.id,
        email="admin@testclient.com",
        password_hash=hash_password("secret123"),
        role="admin",
        is_active=True,
    )
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return u


@pytest.fixture
async def auditor_user(db: AsyncSession, client):
    from app.models.user import User

    u = User(
        id=uuid.uuid4(),
        client_id=client.id,
        email="auditor@testclient.com",
        password_hash=hash_password("secret123"),
        role="auditor",
        is_active=True,
    )
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return u


@pytest.fixture
async def async_client(db: AsyncSession, monkeypatch):
    """HTTP client overriding get_db to use the test session."""
    from app.api.dependencies import get_db

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()
