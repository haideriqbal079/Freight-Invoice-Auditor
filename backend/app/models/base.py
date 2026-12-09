"""Shared base mixin for all models."""

import uuid
from datetime import datetime, timezone
from typing import Annotated

from sqlalchemy import DateTime, func, JSON
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

#: JSON column that renders as JSONB on PostgreSQL and generic JSON on SQLite
#: (so the test suite can run on SQLite without a live PostgreSQL instance).
JSONB_OR_JSON = JSON().with_variant(JSONB, "postgresql")

#: Primary key type used across all tables.
#: UUIDs are generated client-side (default=uuid.uuid4) so the migration is
#: portable across SQLite (tests) and PostgreSQL (production). No pgcrypto
#: extension is required on the database.
UUID_PK = Annotated[
    uuid.UUID,
    mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    ),
]

#: Timestamp columns.
CreatedAt = Annotated[
    datetime,
    mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    ),
]
UpdatedAt = Annotated[
    datetime,
    mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    ),
]


class Base(DeclarativeBase):
    """Declarative base with UUID primary keys and created_at timestamps."""

    id: Mapped[UUID_PK]
    created_at: Mapped[CreatedAt]
