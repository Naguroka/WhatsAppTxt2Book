from __future__ import annotations

import base64
from abc import ABC, abstractmethod
from typing import Any

import httpx
import structlog

from ..config import load_settings

logger = structlog.get_logger(__name__)


class SMSProvider(ABC):
    @abstractmethod
    async def send_verification_code(self, phone_number: str, code: str, ttl_minutes: int) -> None:
        ...

    @abstractmethod
    async def send_message(self, phone_number: str, body: str) -> None:
        ...


class DummySMSProvider(SMSProvider):
    async def send_verification_code(self, phone_number: str, code: str, ttl_minutes: int) -> None:
        logger.info(
            "sms.dummy.send_verification",
            phone_number=phone_number,
            code=code,
            ttl_minutes=ttl_minutes,
        )

    async def send_message(self, phone_number: str, body: str) -> None:
        logger.info("sms.dummy.send_message", phone_number=phone_number, body=body)


class TwilioSMSProvider(SMSProvider):
    def __init__(self, account_sid: str, auth_token: str, messaging_from: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.messaging_from = messaging_from
        self._auth_header = self._build_basic_auth_header()

    def _build_basic_auth_header(self) -> dict[str, str]:
        auth = f"{self.account_sid}:{self.auth_token}".encode("utf-8")
        return {"Authorization": f"Basic {base64.b64encode(auth).decode('ascii')}"}

    async def send_verification_code(self, phone_number: str, code: str, ttl_minutes: int) -> None:
        body = f"Your booking verification code is {code}. It expires in {ttl_minutes} minutes."
        await self.send_message(phone_number, body)

    async def send_message(self, phone_number: str, body: str) -> None:
        payload = {
            "To": phone_number,
            "From": self.messaging_from,
            "Body": body,
        }
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, data=payload, headers=self._auth_header)
            response.raise_for_status()
        logger.info("sms.twilio.sent", to=phone_number)


async def build_sms_provider(settings_path: str | None = None) -> SMSProvider:
    settings = load_settings(settings_path)
    provider = settings.sms.provider.lower()
    if provider == "twilio":
        twilio_settings = settings.twilio
        if not twilio_settings.account_sid or not twilio_settings.auth_token:
            logger.warning("Twilio credentials missing; falling back to dummy provider")
            return DummySMSProvider()
        return TwilioSMSProvider(
            account_sid=twilio_settings.account_sid,
            auth_token=twilio_settings.auth_token,
            messaging_from=settings.sms.from_number,
        )
    logger.info("Using dummy SMS provider", provider=provider)
    return DummySMSProvider()


__all__ = ["SMSProvider", "TwilioSMSProvider", "DummySMSProvider", "build_sms_provider"]
