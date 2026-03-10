from __future__ import annotations

import asyncio
from typing import Optional

import structlog

try:  # Optional dependency handling
    from twilio.base.exceptions import TwilioRestException
    from twilio.rest import Client
except ImportError:  # pragma: no cover - twilio extra not installed
    Client = None  # type: ignore
    TwilioRestException = Exception  # type: ignore

logger = structlog.get_logger(__name__)


class TwilioVerifyClient:
    def __init__(self, account_sid: str, auth_token: str, service_sid: str) -> None:
        if Client is None:  # pragma: no cover - guard when dependency missing
            raise RuntimeError("twilio package is required for Twilio verification support")
        self._client = Client(account_sid, auth_token)
        self._service_sid = service_sid

    async def send_verification(self, to_number: str, channel: str = "sms") -> str:
        """Trigger Twilio Verify to send a code to the user."""
        def _send() -> str:
            verification = (
                self._client.verify.v2.services(self._service_sid)
                .verifications
                .create(to=to_number, channel=channel)
            )
            return verification.sid

        verification_sid = await asyncio.to_thread(_send)
        logger.info("twilio.verify.sent", to=to_number, verification_sid=verification_sid)
        return verification_sid

    async def check_verification(self, to_number: str, code: str) -> tuple[bool, Optional[str]]:
        """Validate the provided code with Twilio Verify."""
        def _check() -> tuple[bool, Optional[str]]:
            try:
                result = (
                    self._client.verify.v2.services(self._service_sid)
                    .verification_checks
                    .create(to=to_number, code=code)
                )
                return result.status == "approved", result.status
            except TwilioRestException as exc:  # pragma: no cover - network failure
                logger.warning("twilio.verify.error", error=str(exc))
                return False, None

        return await asyncio.to_thread(_check)


def build_twilio_verify_client(
    account_sid: str,
    auth_token: str,
    service_sid: str,
) -> TwilioVerifyClient | None:
    if not (account_sid and auth_token and service_sid):
        return None
    if Client is None:
        logger.warning("twilio package not installed; Twilio Verify disabled")
        return None
    return TwilioVerifyClient(account_sid, auth_token, service_sid)


__all__ = ["TwilioVerifyClient", "build_twilio_verify_client"]
