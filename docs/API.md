# API examples

Base: http://127.0.0.1:8040

## Lead capture

POST /api/leads

    {
      "name":"Amina Example",
      "email":"amina@example.test",
      "phone":"+14155550123",
      "service":"Roof repair",
      "source":"website",
      "urgency":"today",
      "budget":4500,
      "message":"Please send a roof inspection estimate.",
      "consent_email":true,
      "consent_sms":false
    }

Result is a lead with score, priority, reasons and duplicate flag. Duplicate email or phone prevents another record.

## CRM stage

POST /api/leads/{lead_id}/stage

    {"stage":"qualified"}

Allowed: new, contacted, qualified, booked, won, lost.

## Follow-up drafts

POST /api/leads/{lead_id}/followups

    {"channel":"email"}

Requires matching channel consent and contact details, and a non-closed lead. Returns 3 unsent drafts. The complete route records a manual step; it does not verify an actual email or SMS was delivered.

## Appointment request

POST /api/leads/{lead_id}/appointments

    {"requested_at":"2027-01-20T15:00:00+00:00","note":"Afternoon preferred"}

Time must include a timezone and fall within the next 365 days. This is a request, not a confirmed calendar booking.

## Webhook authentication

POST /api/webhooks/lead with the same JSON as lead capture and the signed headers:

    X-LeadRescue-Timestamp: current Unix epoch seconds
    X-LeadRescue-Event-ID: event-unique-0001
    X-LeadRescue-Signature: HMAC-SHA256 hex digest

The digest is calculated over the exact bytes of timestamp + "." + raw JSON body. Use the shared secret stored only on the server. Replay protection requires a timestamp within five minutes and an event ID.

## Optional AI draft

POST /api/leads/{lead_id}/ai-draft

Disabled without a private provider. If enabled, requires contact consent and returns text marked for human review, never an automatically sent message.
