"""SQLAlchemy models package — imports all models so Alembic autogenerate sees them."""

from app.models.agreement import Agreement  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.client import Client  # noqa: F401
from app.models.dispute_email import DisputeEmail  # noqa: F401
from app.models.file_upload import FileUpload  # noqa: F401
from app.models.finding import Finding  # noqa: F401
from app.models.invoice import Invoice  # noqa: F401
from app.models.invite_token import InviteToken  # noqa: F401
from app.models.invoice_line import InvoiceLine  # noqa: F401
from app.models.outbox import Outbox  # noqa: F401
from app.models.shipment import Shipment  # noqa: F401
from app.models.user import User  # noqa: F401

__all__ = [
    "Agreement",
    "AuditLog",
    "Client",
    "DisputeEmail",
    "FileUpload",
    "Finding",
    "InviteToken",
    "Invoice",
    "InvoiceLine",
    "Outbox",
    "Shipment",
    "User",
]
