from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings
from ..models import BookingRequest, BookingStatus
from ..services.booking import BookingOrchestrator
from ..services.verification import VerificationService
from ..utils.security import validate_twilio_signature
from .dependencies import (
    get_db_session,
    get_orchestrator,
    get_settings,
    get_verification_service,
)
from .schemas import (
    BookingResponse,
    HealthResponse,
    InboundWhatsAppMessage,
    VerificationRequest,
    VerificationResponse,
)
from .admin import admin_router

router = APIRouter()

router.include_router(admin_router, prefix="/admin", tags=["admin"])


@router.get("/health", response_model=HealthResponse)
async def healthcheck() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post(
    "/webhooks/whatsapp",
    response_model=BookingResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def whatsapp_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    orchestrator: BookingOrchestrator = Depends(get_orchestrator),
    settings: Settings = Depends(get_settings),
) -> BookingResponse:
    raw_payload, is_json = await _extract_raw_payload(request)

    if settings.sms.provider.lower() == "twilio" and settings.twilio.auth_token and not is_json:
        signature = request.headers.get("X-Twilio-Signature")
        if not signature:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing Twilio signature")
        url = str(request.url)
        if not validate_twilio_signature(url, raw_payload, signature, settings.twilio.auth_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Twilio signature")

    inbound = _build_inbound_message(raw_payload)

    booking = await orchestrator.handle_incoming_message(
        session,
        channel_type="whatsapp",
        channel_address=inbound.to_number,
        customer_phone=inbound.from_number,
        message_body=inbound.body,
        metadata=inbound.metadata,
    )

    return BookingResponse(
        booking_id=booking.id,
        status=booking.status.value,
        requested_start=booking.requested_start,
        requested_end=booking.requested_end,
        business_id=booking.business_id,
    )


@router.post("/bookings/{booking_id}/verify", response_model=VerificationResponse)
async def verify_booking(
    booking_id: str,
    payload: VerificationRequest,
    session: AsyncSession = Depends(get_db_session),
    orchestrator: BookingOrchestrator = Depends(get_orchestrator),
    verification_service: VerificationService = Depends(get_verification_service),
) -> VerificationResponse:
    booking = await session.get(BookingRequest, booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    verified = await verification_service.verify_code(session, booking_id, payload.code)
    await session.refresh(booking)

    if verified:
        booking = await orchestrator.complete_booking(session, booking_id)
        status_value = booking.status.value
    else:
        status_value = booking.status.value

    return VerificationResponse(booking_id=booking_id, verified=verified, status=status_value)


async def _extract_raw_payload(request: Request) -> tuple[dict[str, str], bool]:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
        return {str(k): str(v) for k, v in body.items()}, True

    form = await request.form()
    # FormData may contain lists; convert to first value string pairs
    return {key: value for key, value in form.multi_items()}, False


def _build_inbound_message(payload: dict[str, str]) -> InboundWhatsAppMessage:
    from_number = payload.get("From") or payload.get("from") or payload.get("from_number")
    to_number = payload.get("To") or payload.get("to") or payload.get("to_number")
    body = payload.get("Body") or payload.get("body") or payload.get("text")

    if not (from_number and to_number and body):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload")

    metadata = {
        key: value
        for key, value in payload.items()
        if key not in {"From", "from", "from_number", "To", "to", "to_number", "Body", "body", "text"}
    }

    return InboundWhatsAppMessage(
        from_number=_normalise_address(from_number),
        to_number=_normalise_address(to_number),
        body=body,
        metadata=metadata,
    )


def _normalise_address(address: str) -> str:
    if address.startswith("whatsapp:"):
        return address
    if address.startswith("+"):
        return f"whatsapp:{address}"
    return address


__all__ = ["router"]
