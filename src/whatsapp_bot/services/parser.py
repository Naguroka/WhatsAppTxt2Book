from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import dateparser
import phonenumbers
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ParsedMessage:
    requested_start: datetime | None
    requested_end: datetime | None
    customer_name: str | None
    additional_notes: str | None
    metadata: dict[str, Any]


class MessageParser:
    def __init__(self, timezone: str):
        self.timezone = timezone

    def parse(self, message: str) -> ParsedMessage:
        logger.info("parser.message", message=message)
        parsed_start = self._parse_datetime(message)
        parsed_end = None
        name = self._extract_name(message)
        metadata: dict[str, Any] = {}

        participants = self._extract_participants(message)
        if participants:
            metadata["participants"] = participants

        if parsed_start and participants:
            metadata["duration_minutes"] = 60

        return ParsedMessage(
            requested_start=parsed_start,
            requested_end=parsed_end,
            customer_name=name,
            additional_notes=message,
            metadata=metadata,
        )

    def _parse_datetime(self, message: str) -> datetime | None:
        settings = {
            "RETURN_AS_TIMEZONE_AWARE": True,
            "PREFER_DATES_FROM": "future",
            "TIMEZONE": self.timezone,
        }
        parsed = dateparser.parse(message, settings=settings)
        if parsed:
            return parsed
        return None

    @staticmethod
    def _extract_name(message: str) -> str | None:
        pattern = r"(?:name is|i\'m|i am)\s+([A-Z][a-z]+)"
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            return match.group(1).title()
        return None

    @staticmethod
    def _extract_participants(message: str) -> int | None:
        pattern = r"(\d+)\s+(?:people|persons|participants|guests)"
        match = re.search(pattern, message)
        if match:
            return int(match.group(1))
        return None

    @staticmethod
    def sanitise_phone(phone: str, default_country_code: str) -> str:
        if phone.startswith("+"):
            return phone
        parsed = phonenumbers.parse(phone, default_country_code)
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


__all__ = ["MessageParser", "ParsedMessage"]
