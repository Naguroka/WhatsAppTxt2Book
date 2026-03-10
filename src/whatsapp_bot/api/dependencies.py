from __future__ import annotations

from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings, load_settings
from ..db import get_session as _get_session
from ..services.booking import BookingOrchestrator
from ..services.business import BusinessService
from ..services.verification import VerificationService, build_verification_service

_settings = load_settings()
_business_service = BusinessService(_settings)
_verification_service: VerificationService | None = None
_orchestrator: BookingOrchestrator | None = None


def get_settings() -> Settings:
    return _settings


async def get_db_session() -> AsyncIterator[AsyncSession]:
    async with _get_session() as session:
        yield session


async def get_verification_service() -> VerificationService:
    global _verification_service
    if _verification_service is None:
        _verification_service = await build_verification_service()
    return _verification_service


async def get_orchestrator() -> BookingOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        verification_service = await get_verification_service()
        _orchestrator = BookingOrchestrator(
            verification_service=verification_service,
            business_service=_business_service,
            settings=_settings,
        )
    return _orchestrator


__all__ = [
    "get_db_session",
    "get_orchestrator",
    "get_settings",
    "get_verification_service",
]
