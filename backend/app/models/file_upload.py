"""File upload record — metadata for validated uploaded files."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUID_PK, CreatedAt


class FileUpload(Base):
    __tablename__ = "file_uploads"

    id: Mapped[UUID_PK]
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    virus_scanned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[CreatedAt]

    client: Mapped["Client"] = relationship(back_populates="file_uploads")

    def __repr__(self) -> str:
        return f"<FileUpload(id={self.id}, filename={self.original_filename})>"
