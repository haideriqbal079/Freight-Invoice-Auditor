"""Invoice endpoints — list, detail, upload."""

from __future__ import annotations

from decimal import Decimal
from datetime import datetime
from uuid import UUID
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db, require_auditor_or_admin
from app.db.session import AsyncSession
from app.core.config import settings
from app.models.client import Client
from app.models.invoice import Invoice
from app.models.invoice_line import InvoiceLine
from app.models.finding import Finding
from app.models.file_upload import FileUpload
from app.schemas.invoice import (
    InvoiceListOut,
    InvoiceListResponse,
    InvoiceOut,
    InvoiceCreate,
    InvoiceLineOut,
)
from app.extraction.validation import validate_file

router = APIRouter()


@router.get("", response_model=InvoiceListResponse)
async def list_invoices(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List invoices for the current user's client with filters and pagination."""
    stmt = select(Invoice).where(Invoice.client_id == current_user.client_id)

    if status:
        stmt = stmt.where(Invoice.status == status)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery()))

    result = await db.execute(
        stmt.offset(skip).limit(limit).order_by(Invoice.created_at.desc())
    )
    items = result.scalars().all()

    # Count findings for each invoice
    items_with_counts = []
    for inv in items:
        finding_count = await db.scalar(
            select(func.count()).select_from(
                select(Finding.id).where(Finding.invoice_id == inv.id).subquery()
            )
        )
        items_with_counts.append(
            InvoiceListOut(
                id=inv.id,
                client_id=inv.client_id,
                agreement_id=inv.agreement_id,
                original_filename=inv.original_filename,
                file_type=inv.file_type,
                status=inv.status,
                confidence_score=inv.confidence_score,
                total_billed=(
                    Decimal(str(inv.extracted_fields.get("total", 0)))
                    if inv.extracted_fields and inv.extracted_fields.get("total")
                    else None
                ),
                findings_count=finding_count or 0,
                created_at=inv.created_at,
            )
        )

    return InvoiceListResponse(
        items=items_with_counts,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{invoice_id}", response_model=InvoiceOut)
async def get_invoice(
    invoice_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single invoice with its extracted fields."""
    result = await db.execute(
        select(Invoice).where(
            Invoice.id == invoice_id, Invoice.client_id == current_user.client_id
        )
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return InvoiceOut.model_validate(invoice)


@router.post("", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
async def upload_invoice(
    file: Annotated[UploadFile, File(...)],
    current_user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Upload an invoice file for processing."""
    import uuid as uuid_mod
    import os

    # Read file content
    content = await file.read()

    # Validate file
    validation = validate_file(
        file.filename or "upload.pdf",
        content,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
        max_pages=settings.MAX_PDF_PAGES,
    )
    if not validation.ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=validation.reason)

    # Store file with generated name (never original filename)
    ext = (file.filename or "upload.pdf").split(".")[-1] if "." in (file.filename or "") else "pdf"
    stored_name = f"{uuid_mod.uuid4().hex}.{ext}"
    stored_path = f"{settings.UPLOAD_DIR}/{stored_name}"
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    with open(stored_path, "wb") as f:
        f.write(content)

    # Create file_upload record
    file_upload = FileUpload(
        id=uuid_mod.uuid4(),
        client_id=current_user.client_id,
        original_filename=file.filename or "upload.pdf",
        stored_path=stored_path,
        mime_type=validation.mime_type or "application/pdf",
        size_bytes=len(content),
        uploaded_by=current_user.id,
        virus_scanned=False,
    )
    db.add(file_upload)
    await db.flush()

    # Create invoice record
    invoice = Invoice(
        id=uuid_mod.uuid4(),
        client_id=current_user.client_id,
        original_filename=file.filename or "upload.pdf",
        file_path=stored_path,
        file_type=(file.filename.split(".")[-1] if "." in (file.filename or "") else "pdf"),
        status="uploaded",
    )
    db.add(invoice)
    await db.flush()
    await db.refresh(invoice)

    return InvoiceOut.model_validate(invoice)


@router.get("/{invoice_id}/lines", response_model=list[InvoiceLineOut])
async def get_invoice_lines(
    invoice_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get line items for an invoice."""
    # Verify invoice belongs to client
    result = await db.execute(
        select(Invoice).where(
            Invoice.id == invoice_id, Invoice.client_id == current_user.client_id
        )
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    result = await db.execute(
        select(InvoiceLine).where(InvoiceLine.invoice_id == invoice_id).order_by(
            InvoiceLine.line_number
        )
    )
    lines = result.scalars().all()
    return [InvoiceLineOut.model_validate(l) for l in lines]
