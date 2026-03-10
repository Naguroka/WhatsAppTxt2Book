from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class BookingResponse(BaseModel):
    booking_id: str
    status: str
    requested_start: datetime | None
    requested_end: datetime | None
    business_id: str


class VerificationRequest(BaseModel):
    code: str


class VerificationResponse(BaseModel):
    booking_id: str
    verified: bool
    status: str


class HealthResponse(BaseModel):
    status: str


class InboundWhatsAppMessage(BaseModel):
    from_number: str
    to_number: str
    body: str
    metadata: dict[str, Any] = {}


__all__ = [
    "BookingResponse",
    "VerificationRequest",
    "VerificationResponse",
    "HealthResponse",
    "InboundWhatsAppMessage",
]
