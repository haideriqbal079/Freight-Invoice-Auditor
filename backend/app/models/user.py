"""User model — belongs to a client, authenticates via email/password + JWT."""

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUID_PK, CreatedAt, UpdatedAt


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="auditor", nullable=False)  # admin | auditor | viewer | client
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]

    client: Mapped["Client"] = relationship(back_populates="users")
    invite_tokens_created: Mapped[list["InviteToken"]] = relationship(
        back_populates="created_by"
    )

    __table_args__ = (
        # Ensure email is unique within a client (not globally).
        sa.UniqueConstraint("client_id", "email", name="uq_users_client_id_email"),
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email}, client_id={self.client_id})>"
