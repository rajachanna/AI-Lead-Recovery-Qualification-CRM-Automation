# LeadRescue AI

**Consent-first lead recovery, qualification and CRM workflow automation for service businesses.**

[**Live fictional demo**](https://rajachanna.github.io/AI-Lead-Recovery-Qualification-CRM-Automation/) · [NextGen Tech Solutions](https://nextgentechdev.com)

![LeadRescue dashboard](docs/dashboard-desktop.png)

> **Scope:** A real local Python/FastAPI backend with SQLite, qualification rules, deduplication, approval-first outreach drafts, appointment requests and signed inbound webhooks. Public GitHub Pages hosts a **fictional browser-only preview**, not the backend. No SMS, WhatsApp, email, CRM, calendar, payment or external lead account is connected. No messages are sent, and no appointments are externally booked.

## Business problem

Leads requesting estimates and appointments get lost in inboxes, missed calls and handoffs. LeadRescue gives small service businesses one workspace to capture, qualify and prioritize inquiries, track sales pipeline stages, prepare follow-ups after explicit customer consent, and keep an audit trail.

## Features

- Responsive sales dashboard, lead inbox, visual CRM pipeline, task review queue and activity stream.
- Lead capture via local API and browser form; normalized contact deduplication.
- Explainable hot/warm/cold scoring based on urgency, budget, service and inquiry completeness. **Rules-based, not predictive AI.**
- Atomic SQLite transactions for duplicate capture and webhook replay prevention.
- CRM stages: new, contacted, qualified, booked, won, lost.
- Consent-aware follow-up scheduling: 3 unsent drafts at +15 minutes, +1 day and +3 days.
- Opt-out support automatically revokes consent and cancels remaining scheduled drafts.
- Mark a draft manually complete; **does not mean the message was delivered**.
- Appointment **requests** with timestamp and notes, no calendar confirmation.
- Signed HMAC-SHA256 inbound lead webhook with a 5-minute validity window and event-id idempotency.
- Optional, explicit AI-generated outreach draft using a private OpenAI-compatible provider. No auto-send.
- GitHub Actions CI, Docker reference and full technical documentation.

## Screenshots

| Desktop | Mobile |
|---|---|
| ![Desktop dashboard](docs/dashboard-desktop.png) | ![Mobile dashboard](docs/dashboard-mobile.png) |

## Run locally

Python 3.10+ required:

    git clone https://github.com/rajachanna/AI-Lead-Recovery-Qualification-CRM-Automation.git
    cd AI-Lead-Recovery-Qualification-CRM-Automation
    python -m venv .venv

Windows PowerShell activate:

    .venv\Scripts\Activate.ps1

Linux/macOS activate:

    source .venv/bin/activate

Start the application:

    pip install -r requirements.txt
    python server.py

Open **http://127.0.0.1:8040/**.

The local backend starts with an empty database at data/leads.sqlite3. The public Pages preview contains clearly fictional sample data and stores any sample interactions in your own browser only.

## Main endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Service capabilities and connection state |
| GET | /api/metrics | Pipeline, draft and appointment counts |
| GET | /api/leads | Lead inbox |
| POST | /api/leads | Capture and qualify one inquiry |
| GET | /api/leads/{id} | Lead and score explanation |
| POST | /api/leads/{id}/stage | Update CRM stage |
| POST | /api/leads/{id}/opt-out | Cancel pending drafts and revoke consent |
| GET | /api/followups | Review unsent task drafts |
| POST | /api/leads/{id}/followups | Schedule 3 permission-based drafts |
| POST | /api/followups/{id}/complete | Mark manually completed |
| GET | /api/appointments | Appointment requests |
| POST | /api/leads/{id}/appointments | Record requested time |
| GET | /api/events | Local audit history |
| POST | /api/webhooks/lead | Signed, idempotent webhook intake |
| POST | /api/leads/{id}/ai-draft | Optional unsent LLM suggestion |

See [API examples](docs/API.md), [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md) and [Deployment](docs/DEPLOYMENT.md).

## Explainable scoring

- Base score: 8 points.
- Urgency: today +35, week +26, month +14, researching +4.
- Budget: at least USD 5,000 +27, at least USD 1,500 +20, at least USD 500 +12.
- Specified service +10; message with 40+ characters +9.
- Both phone and email +8; website/referral origin +4.
- Cap at 100. Hot is 70+, warm is 40–69, cold below 40.

This score is a rule-based workflow priority, **not a forecast, buyer-intent prediction or guaranteed conversion**.

## Webhook verification

Set a 24+ character LEADRESCUE_WEBHOOK_SECRET in the private server environment, and include:

- X-LeadRescue-Timestamp: current Unix seconds.
- X-LeadRescue-Event-ID: unique event ID between 8 and 120 safe characters.
- X-LeadRescue-Signature: lowercase hex HMAC-SHA256 using that secret over the exact bytes of timestamp + period + raw JSON body.

The server rejects expired timestamps outside 300 seconds, invalid signatures and large bodies. Event IDs are idempotent. With no secret configured, the webhook is disabled (HTTP 503).

## Optional AI drafts

Default lead scoring and follow-up templates are deterministic. For optional model-generated text, configure server-side values:

    LLM_BASE_URL=https://your-approved-provider.example/v1
    LLM_API_KEY=your-private-key
    LLM_MODEL=your-model

Only explicit requests for an AI draft send limited inquiry information to that provider. All suggestions require human review. Nothing is delivered to contacts.

## Testing

    python -m unittest discover -s tests -v
    python -m compileall -q leadrescue server.py
    node --check web/app.js

Docker reference: docker compose up --build. Compose binds only localhost port 8040 and uses a persistent named volume.

## Production boundary

**Do not expose this local development API to public networks.** It lacks user authentication, tenant isolation, RBAC, audit integrity controls, encryption at rest, outbound provider delivery integration, CRM OAuth, live opt-out webhook ingestion, production rate limits and operational hardening. Deploy customer-specific systems only after implementing these and reviewing applicable privacy, anti-spam and consent rules.

## Contact & Collaboration

**Telegram:** [@Mukhtiarali_99](https://t.me/Mukhtiarali_99)

**Website:** [NextGen Tech Solutions](https://nextgentechdev.com)

MIT license — see [LICENSE](LICENSE).
