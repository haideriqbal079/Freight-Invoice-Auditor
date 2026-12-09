"""Client endpoints (stub — fleshed out in later phases)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_clients():
    return []


@router.post("", status_code=201)
def create_client():
    return {"id": None, "name": None, "slug": None}
