from __future__ import annotations

import asyncio
import uuid
from typing import Any

import structlog

from .base import BookingDetails, BookingIntegration, IntegrationContext
from .registry import register_integration

logger = structlog.get_logger(__name__)


class DemoCalendlyIntegration(BookingIntegration):
    """Example integration that mimics pushing bookings to Calendly."""

    integration_type = "demo.calendly"

    async def create_booking(self, details: BookingDetails) -> dict[str, Any]:
        api_token = self.context.credentials.get("api_token")
        if not api_token:
            raise ValueError("Calendly API token is required")

        payload = {
            "calendar_id": self.context.settings.get("calendar_id", "primary"),
            "invitee": {
                "name": details.customer_name,
                "email": details.metadata.get("email"),
                "timezone": details.timezone,
                "phone": details.customer_phone,
            },
            "event": {
                "start_time": details.requested_start,
                "end_time": details.requested_end,
            },
            "metadata": details.metadata,
        }

        logger.info(
            "calendly.booking.create",
            business_id=self.context.business_id,
            integration_id=self.context.integration_id,
            payload=payload,
        )

        # Simulate network call (replace with real Calendly API call)
        await asyncio.sleep(0)
        # In production, replace the block below with a real Calendly API invocation using httpx.
        fake_reference = f"cal-{self.context.business_id[:6]}-{uuid.uuid4().hex[:8]}"
        data = {"reference": fake_reference, "status": "accepted", "payload": payload}

        logger.info(
            "calendly.booking.created",
            business_id=self.context.business_id,
            integration_id=self.context.integration_id,
            response=data,
        )
        return data

    async def cancel_booking(self, booking_reference: str, reason: str | None = None) -> None:
        api_token = self.context.credentials.get("api_token")
        if not api_token:
            raise ValueError("Calendly API token is required")

        logger.info(
            "calendly.booking.cancel",
            business_id=self.context.business_id,
            integration_id=self.context.integration_id,
            booking_reference=booking_reference,
            reason=reason,
        )
        await asyncio.sleep(0)
        # Replace with actual cancellation call in production.


register_integration(DemoCalendlyIntegration.integration_type, DemoCalendlyIntegration)


__all__ = ["DemoCalendlyIntegration"]
