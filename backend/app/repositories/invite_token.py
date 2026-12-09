"""Invite token repository — scoped to a single client."""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.db.session import AsyncSession
from app.models.invite_token import InviteToken
from app.models.user import User
from app.repositories.base import BaseRepository


class InviteTokenRepository(BaseRepository):
    def __init__(self, session: AsyncSession, client_id=None):
        super().__init__(session, InviteToken, client_id=client_id)

    async def create_invite(
        self,
        email: str,
        created_by_user_id: uuid.UUID | None = None,
        expires_in_hours: int = 72,
    ) -> InviteToken:
        """Create a single-use invite token bound to this client and email.

        Returns the InviteToken with `raw_token` set on the instance (plaintext,
        shown to the admin only once). The stored value is hashed.
        """
        import uuid

        raw_token = InviteToken.generate_raw_token()
        token_hash = InviteToken.hash_token(raw_token)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=expires_in_hours)

        invite = InviteToken(
            id=uuid.uuid4(),
            client_id=self.client_id,
            email=email.lower(),
            token_hash=token_hash,
            expires_at=expires_at,
            created_by_user_id=created_by_user_id,
        )
        self.session.add(invite)
        await self.session.flush()
        await self.session.refresh(invite)
        # Attach plaintext once for the caller; never persisted.
        invite.raw_token = raw_token  # type: ignore[attr-defined]
        return invite

    async def get_valid_invite(self, email: str, raw_token: str) -> InviteToken | None:
        """Find a valid (unused, unexpired) invite matching email + raw token."""
        from sqlalchemy import select as _select

        stmt = _select(InviteToken).where(
            InviteToken.email == email.lower(),
        )
        stmt = self._scope_by_client(stmt)
        result = await self.session.execute(stmt)
        for invite in result.scalars().all():
            if invite.is_valid() and InviteToken.verify_token(raw_token, invite.token_hash):
                return invite
        return None

    async def mark_used(self, invite: InviteToken) -> None:
        invite.used_at = datetime.now(timezone.utc)
        await self.session.flush()

    @staticmethod
    def verify_token(raw_token: str, token_hash: str) -> bool:
        from app.core.security import pwd_context

        return pwd_context.verify(raw_token, token_hash)

    async def get_by_email(self, email: str):
        from sqlalchemy import select as _select

        stmt = _select(InviteToken).where(InviteToken.email == email.lower())
        stmt = self._scope_by_client(stmt)
        result = await self.session.execute(stmt)
        return result.scalars().all()
