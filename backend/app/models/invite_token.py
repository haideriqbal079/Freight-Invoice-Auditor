"""Invite token — single-use, expiring, email-bound registration invite."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.models.base import Base, UUID_PK, CreatedAt


class InviteToken(Base):
    __tablename__ = "invite_tokens"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    # Argon2/ bcrypt hash of the raw token.
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[CreatedAt]

    client: Mapped["Client"] = relationship(back_populates="invite_tokens")
    created_by: Mapped["User | None"] = relationship(back_populates="invite_tokens_created")

    def _utc_now(self) -> datetime:
        return datetime.now(timezone.utc)

    def _as_aware(self, dt: datetime | None) -> datetime | None:
        """Ensure a datetime is timezone-aware (SQLite may store naive datetimes)."""
        if dt is None:
            return None
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt

    def is_expired(self) -> bool:
        expires_at = self._as_aware(self.expires_at)
        if expires_at is None:
            return True
        return self._utc_now() > expires_at

    def is_used(self) -> bool:
        return self.used_at is not None

    def is_valid(self) -> bool:
        return not self.is_used() and not self.is_expired()

    @staticmethod
    def generate_raw_token() -> str:
        """Return a URL-safe single-use invite token (plaintext, only shown once)."""
        import secrets

        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_token(raw_token: str) -> str:
        from app.core.security import pwd_context

        return pwd_context.hash(raw_token)

    @staticmethod
    def verify_token(raw_token: str, token_hash: str) -> bool:
        from app.core.security import pwd_context

        return pwd_context.verify(raw_token, token_hash)

    def __repr__(self) -> str:
        return f"<InviteToken(id={self.id}, email={self.email}, client_id={self.client_id})>"
