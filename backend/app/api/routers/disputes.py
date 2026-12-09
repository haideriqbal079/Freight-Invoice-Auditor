"""Dispute email endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def list_disputes():
    return []


@router.post("", status_code=201)
def create_dispute():
    return {"id": None}
