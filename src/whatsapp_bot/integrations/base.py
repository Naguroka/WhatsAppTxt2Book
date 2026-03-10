from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Mapping

from pydantic import BaseModel


class BookingDetails(BaseModel):
    customer_name: str | None
    customer_phone: str
    requested_start: str | None
    requested_end: str | None
    timezone: str
    metadata: dict[str, Any] = {}


class IntegrationContext(BaseModel):
    business_id: str
    integration_id: str | None
    integration_type: str
    credentials: Mapping[str, Any]
    settings: Mapping[str, Any]


class BookingIntegration(ABC):
    """Base class for booking adapters."""

    integration_type: str

    def __init__(self, context: IntegrationContext):
        self.context = context

    @abstractmethod
    async def create_booking(self, details: BookingDetails) -> dict[str, Any]:
        """Create the booking in the downstream calendar."""

    @abstractmethod
    async def cancel_booking(self, booking_reference: str, reason: str | None = None) -> None:
        """Cancel a previously confirmed booking."""


__all__ = ["BookingDetails", "IntegrationContext", "BookingIntegration"]
