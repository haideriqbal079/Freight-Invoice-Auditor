"""Metadata checks: tables registered on Base.metadata."""

from app.db.session import Base


def test_all_tables_registered():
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
    actual = set(Base.metadata.tables.keys())
    missing = expected - actual
    assert not missing, f"Missing tables: {missing}"
