"""Extraction service wrapper for workflow integration."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.extraction.service import ExtractionService
from app.extraction.schemas import InvoiceExtraction


class ExtractionServiceWrapper:
    """Wrapper around ExtractionService for workflow integration."""

    def __init__(self, session: AsyncSession, extraction_service):
        self.session = session
        self.extraction_service = extraction_service

    async def extract_invoice(
        self,
        filename: str,
        content: bytes,
    ):
        """Extract invoice fields from a document."""
        return await self.extraction_service.extract_invoice(filename, content)

    def parse_invoice_extraction(self, content: str):
        """Parse LLM extraction output into structured data."""
        from app.extraction.schemas import InvoiceExtraction
        import json

        raw = json.loads(content)
        model = InvoiceExtraction.model_validate(raw)
        return model.model_dump()
