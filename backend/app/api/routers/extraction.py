"""Extraction endpoints (stub — dashboard integration in Phase 6).

Invoice/contract extraction is invoked directly by the service layer in this
phase.  These stubs exist so the router module is importable.
"""

from fastapi import APIRouter

router = APIRouter()


@router.post("")
def extract_document():
    return {"status": "stub"}


@router.get("")
def list_extractions():
    return []
