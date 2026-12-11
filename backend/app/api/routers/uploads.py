"""File upload endpoints — list and status."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.db.session import AsyncSession
from app.models.client import Client
from app.models.file_upload import FileUpload
from app.models.user import User

router = APIRouter()


@router.get("", response_model=list[dict])
async def list_uploads(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List file uploads for the current user's client."""
    stmt = select(FileUpload).where(FileUpload.client_id == current_user.client_id)
    result = await db.execute(stmt.offset(skip).limit(limit).order_by(FileUpload.created_at.desc()))
    uploads = result.scalars().all()
    return [
        {
            "id": str(u.id),
            "original_filename": u.original_filename,
            "stored_path": u.stored_path,
            "mime_type": u.mime_type,
            "size_bytes": u.size_bytes,
            "virus_scanned": u.virus_scanned,
            "uploaded_by": str(u.uploaded_by) if u.uploaded_by else None,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in uploads
    ]


@router.get("/{upload_id}", response_model=dict)
async def get_upload(
    upload_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single file upload record."""
    result = await db.execute(
        select(FileUpload).where(
            FileUpload.id == upload_id, FileUpload.client_id == current_user.client_id
        )
    )
    upload = result.scalar_one_or_none()
    if not upload:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File upload not found")
    return {
        "id": str(upload.id),
        "original_filename": upload.original_filename,
        "stored_path": upload.stored_path,
        "mime_type": upload.mime_type,
        "size_bytes": upload.size_bytes,
        "virus_scanned": upload.virus_scanned,
        "uploaded_by": str(upload.uploaded_by) if upload.uploaded_by else None,
        "created_at": upload.created_at.isoformat() if upload.created_at else None,
    }
