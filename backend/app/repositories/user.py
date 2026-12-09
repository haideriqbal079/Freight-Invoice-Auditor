"""User repository."""

from app.db.session import AsyncSession
from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    def __init__(self, session: AsyncSession, client_id=None):
        super().__init__(session, User, client_id=client_id)

    async def get_by_email(self, email: str) -> User | None:
        from sqlalchemy import select

        stmt = select(User).where(User.email == email)
        if self.client_id is not None:
            stmt = stmt.where(User.client_id == self.client_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
