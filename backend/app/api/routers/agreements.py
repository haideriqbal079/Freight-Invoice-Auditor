"""Agreement endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_agreements():
    return []


@router.post("", status_code=201)
def create_agreement():
    return {"id": None}
