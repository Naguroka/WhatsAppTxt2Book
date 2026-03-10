from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class BookingStatus(str, enum.Enum):
    RECEIVED = "received"
    AWAITING_VERIFICATION = "awaiting_verification"
    VERIFIED = "verified"
    INTEGRATION_PENDING = "integration_pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    EXPIRED = "expired"
    FAILED = "failed"


class Business(Base, TimestampMixin):
    __tablename__ = "businesses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    default_integration: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    channels: Mapped[list[BusinessChannel]] = relationship(
        back_populates="business", cascade="all, delete-orphan"
    )
    integrations: Mapped[list[IntegrationConfig]] = relationship(
        back_populates="business", cascade="all, delete-orphan"
    )
    bookings: Mapped[list[BookingRequest]] = relationship(back_populates="business")


class BusinessChannel(Base, TimestampMixin):
    __tablename__ = "business_channels"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    business_id: Mapped[str] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)
    channel_type: Mapped[str] = mapped_column(String(32), nullable=False)
    address: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    channel_metadata: Mapped[dict] = mapped_column("metadata", MutableDict.as_mutable(JSON), default=dict, nullable=False)

    business: Mapped[Business] = relationship(back_populates="channels")


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    country_code: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    bookings: Mapped[list[BookingRequest]] = relationship(back_populates="customer")


class IntegrationConfig(Base, TimestampMixin):
    __tablename__ = "integration_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    business_id: Mapped[str] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)
    integration_type: Mapped[str] = mapped_column(String(128), nullable=False)
    credentials: Mapped[dict] = mapped_column(MutableDict.as_mutable(JSON), default=dict, nullable=False)
    settings: Mapped[dict] = mapped_column(MutableDict.as_mutable(JSON), default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    business: Mapped[Business] = relationship(back_populates="integrations")
    bookings: Mapped[list[BookingRequest]] = relationship(back_populates="integration")


class VerificationToken(Base, TimestampMixin):
    __tablename__ = "verification_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    booking_id: Mapped[str] = mapped_column(
        ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus), default=VerificationStatus.PENDING, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    provider_sid: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    booking: Mapped[BookingRequest] = relationship(back_populates="verification")


class BookingRequest(Base, TimestampMixin):
    __tablename__ = "booking_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    business_id: Mapped[str] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    integration_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("integration_configs.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus), default=BookingStatus.RECEIVED, nullable=False
    )
    requested_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    requested_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    raw_message: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_payload: Mapped[dict] = mapped_column(MutableDict.as_mutable(JSON), default=dict, nullable=False)
    hold_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    business: Mapped[Business] = relationship(back_populates="bookings")
    customer: Mapped[Customer] = relationship(back_populates="bookings")
    integration: Mapped[Optional[IntegrationConfig]] = relationship(back_populates="bookings")
    verification: Mapped[Optional[VerificationToken]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", uselist=False
    )




class TestEntry(Base, TimestampMixin):
    __tablename__ = "test"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="Sample")


class AdminVisTest(Base, TimestampMixin):
    __tablename__ = "admin_vis_test"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contact_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False)
    times_called: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class BookingEvent(Base, TimestampMixin):
    __tablename__ = "booking_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    booking_id: Mapped[str] = mapped_column(
        ForeignKey("booking_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(MutableDict.as_mutable(JSON), default=dict, nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    booking: Mapped[BookingRequest] = relationship()


__all__ = [
    "Business",
    "BusinessChannel",
    "Customer",
    "IntegrationConfig",
    "BookingRequest",
    "BookingStatus",
    "VerificationStatus",
    "VerificationToken",
    "BookingEvent",
    "TestEntry",
    "AdminVisTest",
]

