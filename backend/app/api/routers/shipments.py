"""Shipment endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_shipments():
    return []


@router.post("", status_code=201)
def create_shipment():
    return {"id": None}
