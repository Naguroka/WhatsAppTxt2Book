from __future__ import annotations

import secrets
from datetime import datetime, timedelta

import structlog
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings, load_settings
from ..models import BookingRequest, BookingStatus, VerificationStatus, VerificationToken
from .sms import SMSProvider, build_sms_provider
from .twilio_verify import TwilioVerifyClient, build_twilio_verify_client

logger = structlog.get_logger(__name__)


class VerificationService:
    def __init__(
        self,
        sms_provider: SMSProvider,
        settings: Settings | None = None,
        twilio_verify_client: TwilioVerifyClient | None = None,
    ):
        self.settings = settings or load_settings()
        self.sms_provider = sms_provider
        self.twilio_verify_client = twilio_verify_client

    async def send_verification(self, session: AsyncSession, booking: BookingRequest) -> VerificationToken:
        code_length = self.settings.core.verification_code_length
        code = self._generate_code(code_length) if not self.twilio_verify_client else "twilio"
        expiry = datetime.utcnow() + timedelta(minutes=self.settings.core.verification_expiry_minutes)

        token = VerificationToken(
            booking_id=booking.id,
            code=code,
            expires_at=expiry,
            status=VerificationStatus.PENDING,
        )
        booking.status = BookingStatus.AWAITING_VERIFICATION
        booking.hold_expires_at = expiry

        session.add(token)
        session.add(booking)
        await session.flush()

        if self.twilio_verify_client:
            try:
                provider_sid = await self.twilio_verify_client.send_verification(
                    booking.customer.phone_number
                )
                token.provider_sid = provider_sid
            except Exception as exc:  # pragma: no cover - network failure
                logger.exception(
                    "verification.twilio.send_failed",
                    booking_id=booking.id,
                    customer_phone=booking.customer.phone_number,
                )
                raise
        else:
            await self.sms_provider.send_verification_code(
                phone_number=booking.customer.phone_number,
                code=code,
                ttl_minutes=self.settings.core.verification_expiry_minutes,
            )
            logger.info(
                "verification.code.sent",
                booking_id=booking.id,
                customer_phone=booking.customer.phone_number,
            )
        return token

    async def verify_code(self, session: AsyncSession, booking_id: str, code: str) -> bool:
        result = await session.execute(
            select(VerificationToken)
            .options(selectinload(VerificationToken.booking).selectinload(BookingRequest.customer))
            .where(VerificationToken.booking_id == booking_id)
        )
        token = result.scalar_one_or_none()
        if not token:
            logger.warning("verification.code.missing", booking_id=booking_id)
            return False

        if token.status in {VerificationStatus.EXPIRED, VerificationStatus.FAILED}:
            return False

        if token.expires_at < datetime.utcnow():
            token.status = VerificationStatus.EXPIRED
            token.booking.status = BookingStatus.REJECTED
            await session.flush()
            return False

        if self.twilio_verify_client:
            success, twilio_status = await self.twilio_verify_client.check_verification(
                token.booking.customer.phone_number, code
            )
            if success:
                token.status = VerificationStatus.VERIFIED
                token.booking.status = BookingStatus.VERIFIED
                await session.flush()
                logger.info(
                    "verification.code.verified",
                    booking_id=booking_id,
                    provider="twilio",
                )
                return True

            token.attempts += 1
            if token.attempts >= 3 or (twilio_status and twilio_status.lower() == "canceled"):
                token.status = VerificationStatus.FAILED
                token.booking.status = BookingStatus.REJECTED
            await session.flush()
            return False

        if token.code != code:
            token.attempts += 1
            if token.attempts >= 3:
                token.status = VerificationStatus.FAILED
                token.booking.status = BookingStatus.REJECTED
            await session.flush()
            return False

        token.status = VerificationStatus.VERIFIED
        token.booking.status = BookingStatus.VERIFIED
        await session.flush()

        logger.info("verification.code.verified", booking_id=booking_id)
        return True

    @staticmethod
    def _generate_code(length: int) -> str:
        alphabet = '0123456789'
        return ''.join(secrets.choice(alphabet) for _ in range(length))


async def build_verification_service(settings_path: str | None = None) -> VerificationService:
    settings = load_settings(settings_path)
    sms_provider = await build_sms_provider(settings_path)
    twilio_verify_client = build_twilio_verify_client(
        settings.twilio.account_sid,
        settings.twilio.auth_token,
        settings.twilio.verify_service_sid,
    )
    return VerificationService(
        sms_provider=sms_provider, settings=settings, twilio_verify_client=twilio_verify_client
    )


__all__ = ["VerificationService", "build_verification_service"]
