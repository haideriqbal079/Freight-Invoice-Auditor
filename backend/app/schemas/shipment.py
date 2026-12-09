"""Shipment schemas."""

import uuid
from decimal import Decimal
from pydantic import BaseModel


class ShipmentBase(BaseModel):
    shipment_id: str
    lane: str | None = None
    origin: str | None = None
    destination: str | None = None
    weight: Decimal | None = None
    weight_unit: str | None = None
    pieces: int | None = None
    base_rate: Decimal | None = None
    currency: str | None = None
    surcharges: dict | None = None
    total_expected: Decimal | None = None


class ShipmentCreate(ShipmentBase):
    agreement_id: str | None = None


class ShipmentOut(ShipmentBase):
    id: uuid.UUID
    client_id: uuid.UUID
    agreement_id: uuid.UUID | None = None

    model_config = {"from_attributes": True}
