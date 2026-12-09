"""Finding endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_findings():
    return []


@router.post("", status_code=201)
def create_finding():
    return {"id": None}
