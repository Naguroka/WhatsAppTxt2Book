from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings, load_settings
from ..models import Business, BusinessChannel, IntegrationConfig


class BusinessService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or load_settings()

    async def get_by_channel(self, session: AsyncSession, channel_type: str, address: str) -> Business | None:
        stmt = (
            select(Business)
            .join(BusinessChannel)
            .where(BusinessChannel.channel_type == channel_type)
            .where(BusinessChannel.address == address)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def register_business(
        self,
        session: AsyncSession,
        name: str,
        timezone: str,
        channel_address: str,
        channel_type: str = "whatsapp",
        integration_type: str | None = None,
        integration_credentials: dict[str, Any] | None = None,
        integration_settings: dict[str, Any] | None = None,
        channel_metadata: dict[str, Any] | None = None,
    ) -> Business:
        business = Business(
            name=name,
            timezone=timezone,
            default_integration=integration_type or self.settings.business_default.integration,
        )
        session.add(business)
        await session.flush()

        channel = BusinessChannel(
            business_id=business.id,
            channel_type=channel_type,
            address=channel_address,
            channel_metadata=channel_metadata or {},
        )
        session.add(channel)

        integration = IntegrationConfig(
            business_id=business.id,
            integration_type=integration_type or self.settings.business_default.integration,
            credentials=integration_credentials or {},
            settings=integration_settings or {"calendar_id": self.settings.business_default.calendar_id},
        )
        session.add(integration)

        await session.flush()
        return business


__all__ = ["BusinessService"]

