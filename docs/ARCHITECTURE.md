# Architecture

## Processing

Browser form or signed webhook -> FastAPI input validation -> normalized contacts -> SQLite duplicate detection in an IMMEDIATE transaction -> explainable scoring -> CRM stage -> optional permission-based follow-up drafts -> manual review -> optional appointment request -> audit events.

Lead scoring is rules-based (not a machine learning prediction). All lead and task records remain local in SQLite. No external provider receives contact data unless an approved optional LLM draft endpoint is explicitly invoked.

## Components

- leadrescue/core.py: lead validation, deduplication, deterministic scores, lifecycle, follow-up drafts, appointments and audit.
- leadrescue/api.py: FastAPI routes, HMAC SHA-256 incoming webhooks, size checks and security headers.
- leadrescue/ai.py: optional OpenAI-compatible outreach draft suggestion; never sends.
- web/: responsive dashboard, and fictional localStorage preview on static Pages.
- tests/: unit, concurrency, API, webhook anti-replay and consent tests.

## Follow-up rules

- A contact method and its matching explicit consent flag are required.
- One sequence per lead, with drafts 15 minutes, 24 hours and 72 hours after scheduling.
- Drafts are never automatically sent; completed means manually marked.
- Booked, won, lost or opted-out leads cannot receive new sequences.
- Opt-out cancels every pending follow-up and clears email and SMS consent.

## Planned client-specific integrations

A real delivery project would add customer-authorized HubSpot/Pipedrive OAuth, Meta lead webhook verification, Twilio WhatsApp/SMS, email provider consent/unsubscribe hooks, retryable workers, rate limits, multitenant RBAC, encrypted data, callback confirmations, real calendar API, consent evidence and monitoring.
