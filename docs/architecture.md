# Architecture Overview

## System Context

WhatsApp Txt2Book operates as a stateless API service that receives inbound WhatsApp messages (typically via Twilio), orchestrates verification, and writes booking artefacts to a shared database. Integration adapters connect to external booking engines on behalf of each business tenant.

```
Customer -> WhatsApp -> Provider (Twilio) -> Txt2Book API -> Database
                                              \-> Integration Adapter -> Booking App
```

## Core Components

- **API Layer (FastAPI):** Exposes webhook, verification, and health endpoints. Validates provider signatures and normalises inbound payloads.
- **Service Layer:**
  - `BookingOrchestrator` owns the state machine for booking requests.
  - `VerificationService` issues and validates verification codes.
  - `BusinessService` provisions tenants and resolves routing based on channel address.
  - `MessageParser` extracts intent (time, participants, etc.) from free-form text.
- **Integration Layer:** Abstract base + registry. Each adapter encapsulates authentication, payload mapping, and error handling for a target booking system.
- **Persistence Layer:** Async SQLAlchemy models persist businesses, channels, customers, integrations, bookings, verification tokens, and audit trail events.
- **SMS Provider Layer:** Swappable implementation (Twilio or dummy) to deliver verification codes.

## Data Model Highlights

- `businesses`: Tenant entities with timezone and default integration information.
- `business_channels`: Maps inbound identifiers (WhatsApp numbers) to a specific business.
- `integration_configs`: Credentials + settings per business per downstream provider.
- `booking_requests`: Canonical booking record with lifecycle status and structured payload.
- `verification_tokens`: Holds pending verification codes and attempt tracking.
- `booking_events`: Append-only log for auditing and troubleshooting.

## Booking Lifecycle

1. **Inbound Message:** Webhook receives message, validates signature, normalises addresses.
2. **Routing:** `BusinessService` selects the business via `business_channels`.
3. **Parsing:** `MessageParser` derives structured intent from the free-form message.
4. **Booking Creation:** `BookingOrchestrator` inserts a `booking_requests` row with status `received`.
5. **Verification:** `VerificationService` issues a secure code, updates status to `awaiting_verification`, and dispatches SMS.
6. **Customer Confirms:** Verification endpoint validates the code, updates status to `verified`, and triggers downstream integration.
7. **Integration Execution:** Adapter creates the reservation, returns confirmation info, and status transitions to `confirmed`.
8. **Follow-up:** Events logged throughout for auditing; failures or expirations mark bookings as `rejected`.

## Security & Compliance

- **Webhook validation:** HMAC verification for Twilio signatures prevents spoofed requests.
- **Verification codes:** Random numeric codes with configurable length/expiry; retry threshold prevents brute-force attacks.
- **Data separation:** All multi-tenant operations filter by `business_id`; sensitive connector credentials reside per tenant in `integration_configs` (encrypt at rest in production deployments).
- **Observability:** Structured logs allow redaction and central monitoring; extend with SIEM hooks as needed.

## Scalability Considerations

- FastAPI app is stateless; scale horizontally behind a load balancer.
- Database access uses async connection pooling; tune pool sizes per environment.
- Verification and integration calls can be offloaded to a task/queue system for high throughput scenarios.
- Registry pattern enables separate deployment of integration packages without redeploying core service (via `module:Class` identifiers).

## Extensibility

- Additional communication channels (SMS, web chat) can reuse the orchestrator by adding channel-specific webhook adapters.
- Add admin APIs or dashboards on top of existing services for tenant self-service.
- Replace `MessageParser` with an NLP engine for richer intent extraction while keeping downstream contracts unchanged.

