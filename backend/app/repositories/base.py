"""Base repository with automatic per-client scoping."""

from typing import TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository:
    def __init__(self, session: AsyncSession, model: type[ModelType], client_id=None):
        self.session = session
        self.model = model
        self.client_id = client_id

    def _scope_by_client(self, stmt):
        """Append WHERE client_id = :client_id if the model has a client_id column."""
        if self.client_id is not None and hasattr(self.model, "client_id"):
            stmt = stmt.where(self.model.client_id == self.client_id)
        return stmt

    async def get(self, id) -> ModelType | None:
        stmt = select(self.model).where(self.model.id == id)
        stmt = self._scope_by_client(stmt)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_multi(self, skip: int = 0, limit: int = 100):
        stmt = select(self.model).offset(skip).limit(limit)
        stmt = self._scope_by_client(stmt)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    def _client_id_allowed(self, obj_in: dict) -> dict:
        """Strip a caller-supplied client_id; the scoped value always wins."""
        if self.client_id is not None and hasattr(self.model, "client_id"):
            obj_in = {k: v for k, v in obj_in.items() if k != "client_id"}
        return obj_in

    async def create(self, obj_in: dict) -> ModelType:
        obj_in = self._client_id_allowed(obj_in)
        obj = self.model(**obj_in)
        if self.client_id is not None and hasattr(self.model, "client_id"):
            obj.client_id = self.client_id
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def update(self, db_obj: ModelType, obj_in: dict) -> ModelType | None:
        # Refuse to update a record that does not belong to the scoped client.
        if self.client_id is not None and hasattr(db_obj, "client_id"):
            if getattr(db_obj, "client_id") != self.client_id:
                return None
        obj_in = self._client_id_allowed(obj_in)
        for field, value in obj_in.items():
            setattr(db_obj, field, value)
        await self.session.flush()
        await self.session.refresh(db_obj)
        return db_obj

    async def delete(self, id) -> None:
        stmt = select(self.model).where(self.model.id == id)
        stmt = self._scope_by_client(stmt)
        result = await self.session.execute(stmt)
        obj = result.scalar_one_or_none()
        if obj:
            await self.session.delete(obj)
            await self.session.flush()
