"""Invoice endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_invoices():
    return []


@router.post("", status_code=201)
def create_invoice():
    return {"id": None}
