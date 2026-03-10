from __future__ import annotations

from datetime import datetime
from typing import Any

import structlog
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings, load_settings
from ..models import (
    BookingEvent,
    BookingRequest,
    BookingStatus,
    Business,
    Customer,
    IntegrationConfig,
)
from ..integrations.base import BookingDetails, IntegrationContext
from ..integrations.registry import create_integration
from .business import BusinessService
from .parser import MessageParser
from .verification import VerificationService

logger = structlog.get_logger(__name__)


class BookingOrchestrator:
    def __init__(
        self,
        verification_service: VerificationService,
        business_service: BusinessService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or load_settings()
        self.verification_service = verification_service
        self.business_service = business_service or BusinessService(self.settings)

    async def handle_incoming_message(
        self,
        session: AsyncSession,
        *,
        channel_type: str,
        channel_address: str,
        customer_phone: str,
        message_body: str,
        metadata: dict[str, Any] | None = None,
    ) -> BookingRequest:
        business = await self._resolve_business(session, channel_type, channel_address)
        customer = await self._resolve_customer(session, customer_phone)
        parser = MessageParser(business.timezone)
        parsed = parser.parse(message_body)

        integration = await self._select_integration(session, business)

        booking = BookingRequest(
            business_id=business.id,
            customer_id=customer.id,
            customer=customer,
            integration_id=integration.id if integration else None,
            status=BookingStatus.RECEIVED,
            requested_start=parsed.requested_start,
            requested_end=parsed.requested_end,
            raw_message=message_body,
            parsed_payload={
                "metadata": parsed.metadata,
                "customer_name": parsed.customer_name,
                "source_metadata": metadata or {},
            },
        )
        session.add(booking)
        await session.flush()

        await self._record_event(session, booking.id, "received", {"metadata": metadata})

        await self.verification_service.send_verification(session, booking)
        await self._record_event(session, booking.id, "verification_sent", {})

        return booking

    async def complete_booking(self, session: AsyncSession, booking_id: str) -> BookingRequest:
        booking = await session.get(BookingRequest, booking_id)
        if not booking:
            raise ValueError(f"Booking {booking_id} not found")

        if booking.status != BookingStatus.VERIFIED:
            raise ValueError("Booking must be verified before completion")

        integration = await session.get(IntegrationConfig, booking.integration_id) if booking.integration_id else None
        business = await session.get(Business, booking.business_id)
        if not business:
            raise ValueError("Business not found for booking")

        if not integration:
            raise ValueError("Integration configuration missing")

        await session.refresh(booking, attribute_names=["customer"])
        booking.status = BookingStatus.INTEGRATION_PENDING
        await session.flush()

        context = IntegrationContext(
            business_id=business.id,
            integration_id=integration.id,
            integration_type=integration.integration_type,
            credentials=integration.credentials,
            settings=integration.settings,
        )
        details = BookingDetails(
            customer_name=booking.parsed_payload.get("customer_name"),
            customer_phone=booking.customer.phone_number,
            requested_start=booking.requested_start.isoformat() if booking.requested_start else None,
            requested_end=booking.requested_end.isoformat() if booking.requested_end else None,
            timezone=business.timezone,
            metadata=booking.parsed_payload.get("metadata", {}),
        )

        adapter = create_integration(context, integration.integration_type)
        try:
            response = await adapter.create_booking(details)
        except Exception as exc:
            booking.status = BookingStatus.REJECTED
            await session.flush()
            await self._record_event(
                session, booking.id, "integration_failed", {"error": str(exc)}
            )
            logger.exception("booking.integration_failed", booking_id=booking.id)
            raise

        booking.status = BookingStatus.CONFIRMED
        booking.parsed_payload["integration_response"] = response
        await session.flush()

        await self._record_event(session, booking.id, "confirmed", response)
        logger.info("booking.confirmed", booking_id=booking.id)
        return booking

    async def _resolve_business(
        self, session: AsyncSession, channel_type: str, channel_address: str
    ) -> Business:
        business = await self.business_service.get_by_channel(session, channel_type, channel_address)
        if not business:
            raise ValueError(f"No business configured for {channel_type}:{channel_address}")
        return business

    async def _resolve_customer(self, session: AsyncSession, phone: str) -> Customer:
        stmt = select(Customer).where(Customer.phone_number == phone)
        result = await session.execute(stmt)
        customer = result.scalar_one_or_none()
        if customer:
            return customer
        customer = Customer(phone_number=phone)
        session.add(customer)
        await session.flush()
        return customer

    async def _select_integration(self, session: AsyncSession, business: Business) -> IntegrationConfig | None:
        stmt = (
            select(IntegrationConfig)
            .where(IntegrationConfig.business_id == business.id)
            .where(IntegrationConfig.active == True)
        )
        preferred = business.default_integration
        if preferred:
            stmt = stmt.order_by(
                case((IntegrationConfig.integration_type == preferred, 0), else_=1),
                IntegrationConfig.created_at,
            )
        else:
            stmt = stmt.order_by(IntegrationConfig.created_at)
        stmt = stmt.limit(1)
        result = await session.execute(stmt)
        integration = result.scalar_one_or_none()
        return integration

    async def _record_event(self, session: AsyncSession, booking_id: str, event_type: str, payload: dict[str, Any]) -> None:
        event = BookingEvent(
            booking_id=booking_id,
            event_type=event_type,
            payload=payload,
        )
        session.add(event)
        await session.flush()

    async def expire_stale_bookings(self, session: AsyncSession) -> int:
        stmt = select(BookingRequest).where(
            BookingRequest.status == BookingStatus.AWAITING_VERIFICATION,
            BookingRequest.hold_expires_at < datetime.utcnow(),
        )
        result = await session.execute(stmt)
        expired = 0
        for booking in result.scalars():
            booking.status = BookingStatus.REJECTED
            await self._record_event(session, booking.id, "expired", {})
            expired += 1
        return expired


__all__ = ["BookingOrchestrator"]
