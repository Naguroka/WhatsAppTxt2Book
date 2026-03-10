import pytest
from sqlalchemy import select

from whatsapp_bot.config import load_settings
from whatsapp_bot.db import get_session, init_db
from whatsapp_bot.models import BookingRequest, BookingStatus, VerificationToken
from whatsapp_bot.services.booking import BookingOrchestrator
from whatsapp_bot.services.business import BusinessService
from whatsapp_bot.services.sms import DummySMSProvider
from whatsapp_bot.services.verification import VerificationService


@pytest.mark.asyncio
async def test_end_to_end_booking_flow():
    await init_db()
    settings = load_settings()
    business_service = BusinessService(settings)
    verification_service = VerificationService(DummySMSProvider(), settings)
    orchestrator = BookingOrchestrator(verification_service, business_service, settings)

    channel_address = settings.twilio.whatsapp_number or "whatsapp:+19999999999"

    async with get_session() as session:
        await business_service.register_business(
            session,
            name="Test Business",
            timezone="UTC",
            channel_address=channel_address,
            integration_type="demo.calendly",
            integration_credentials={"api_token": "fake-token"},
        )

    async with get_session() as session:
        booking = await orchestrator.handle_incoming_message(
            session,
            channel_type="whatsapp",
            channel_address=channel_address,
            customer_phone="whatsapp:+12223334444",
            message_body="Hi, my name is Alice. I'd like to book tomorrow at 3pm for 2 people.",
            metadata={"source": "test"},
        )
        await session.flush()
        await session.refresh(booking)
        assert booking.status == BookingStatus.AWAITING_VERIFICATION
        booking_id = booking.id

    async with get_session() as session:
        token_result = await session.execute(
            select(VerificationToken).where(VerificationToken.booking_id == booking_id)
        )
        token_obj = token_result.scalar_one()
        code = token_obj.code

    async with get_session() as session:
        verified = await verification_service.verify_code(session, booking_id, code)
        assert verified is True

    async with get_session() as session:
        completed = await orchestrator.complete_booking(session, booking_id)
        assert completed.status == BookingStatus.CONFIRMED
        assert "integration_response" in completed.parsed_payload

    async with get_session() as session:
        stored = await session.get(BookingRequest, booking_id)
        assert stored.status == BookingStatus.CONFIRMED
