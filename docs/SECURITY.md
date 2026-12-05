# Security and privacy

This project is a **localhost reference MVP**, not a publicly secured multi-tenant system.

- The API defaults to 127.0.0.1. Do not expose it to the public Internet without strong access controls.
- Contact details are stored in local SQLite; implement encrypted storage, backups, retention, erasure and permissions before processing live customer data.
- Follow-ups require explicit channel consent. Opt-out revokes consent and cancels pending drafts.
- No outbound email, SMS, WhatsApp, calls, calendar invites, CRM API writes or payments are implemented.
- Inbound webhooks use HMAC SHA-256, the original payload bytes, a timestamp window and replay-protected event IDs.
- Webhooks fail closed without a configured 24-character secret.
- Model-assisted outreach is optional and disabled by default. An enabled provider receives only the intended lead inquiry details.
- Dynamic user content in the frontend is HTML-escaped; source code includes no real customer secrets.
- Still required before a real deployment: identity and session controls, access roles, CSRF protection, rate limits, network/TLS security, provider OAuth, audit integrity, multi-tenant separation, monitor/alerting, data compliance and unsubscribe management.
