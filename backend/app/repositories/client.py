"""Client repository."""

from app.db.session import AsyncSession
from app.models.client import Client
from app.repositories.base import BaseRepository


class ClientRepository(BaseRepository):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Client)

    async def get_by_slug(self, slug: str) -> Client | None:
        from sqlalchemy import select

        stmt = select(Client).where(Client.slug == slug)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
