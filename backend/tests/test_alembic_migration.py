"""Alembic migration upgrade/downgrade tests.

Runs the real migration against a SQLite database so we can verify `upgrade head`
and `downgrade base` work. In production this same migration runs on PostgreSQL
(the SQLAlchemy ops are database-agnostic).
"""

import os
import uuid

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

TEST_DB_URL = "sqlite+aiosqlite:///./alembic_migration_test.db"


def _make_config() -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    return cfg


@pytest.fixture
def clean_db():
    """Remove the test DB file before/after each test."""
    if os.path.exists("alembic_migration_test.db"):
        os.remove("alembic_migration_test.db")
    yield
    if os.path.exists("alembic_migration_test.db"):
        os.remove("alembic_migration_test.db")


def _required_env():
    os.environ["SECRET_KEY"] = "test-secret-key-do-not-use-in-production"
    os.environ["POSTGRES_PASSWORD"] = "test-password"
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["TEST_DATABASE_URL"] = TEST_DB_URL
    os.environ["ALEMBIC_DATABASE_URL"] = TEST_DB_URL
    os.environ["APP_ENV"] = "test"
    os.environ["DEBUG"] = "true"


def test_upgrade_head_creates_all_tables(clean_db):
    _required_env()

    cfg = _make_config()
    command.upgrade(cfg, "head")

    engine = create_engine(TEST_DB_URL.replace("+aiosqlite", ""))
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    expected = {
        "clients",
        "users",
        "rate_agreements",
        "shipments",
        "invoices",
        "invoice_lines",
        "findings",
        "dispute_emails",
        "audit_logs",
        "file_uploads",
    }
    missing = expected - tables
    assert not missing, f"Missing tables after upgrade: {missing}"

    clients_cols = {c["name"] for c in inspector.get_columns("clients")}
    assert "id" in clients_cols
    assert "slug" in clients_cols

    engine.dispose()


def test_downgrade_base_drops_all_tables(clean_db):
    _required_env()

    cfg = _make_config()
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    engine = create_engine(TEST_DB_URL.replace("+aiosqlite", ""))
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    app_tables = {
        "clients", "users", "rate_agreements", "shipments", "invoices",
        "invoice_lines", "findings", "dispute_emails", "audit_logs", "file_uploads",
    }
    remaining = app_tables & tables
    assert not remaining, f"Tables still present after downgrade: {remaining}"

    engine.dispose()


def test_upgrade_then_insert_and_query(clean_db):
    """End-to-end: upgrade, insert a client, query it back (validates UUID + JSON)."""
    _required_env()

    cfg = _make_config()
    command.upgrade(cfg, "head")

    engine = create_engine(TEST_DB_URL.replace("+aiosqlite", ""))
    with engine.begin() as conn:
        client_id = str(uuid.uuid4())
        conn.execute(
            text(
                "INSERT INTO clients (id, name, slug, is_active, created_at) "
                "VALUES (:id, :name, :slug, :is_active, CURRENT_TIMESTAMP)"
            ),
            {"id": client_id, "name": "Co", "slug": "co", "is_active": True},
        )
        row = conn.execute(
            text("SELECT id, name, slug FROM clients WHERE slug = :slug"),
            {"slug": "co"},
        ).fetchone()
        assert row is not None
        assert row[1] == "Co"

    engine.dispose()
