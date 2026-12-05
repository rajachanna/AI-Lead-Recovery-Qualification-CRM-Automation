# Deployment

## Local

Install Python dependencies and run python server.py. The web UI is at http://127.0.0.1:8040 and the database is data/leads.sqlite3.

Copy .env.example to .env for optional private environment settings. The signed webhook is disabled if LEADRESCUE_WEBHOOK_SECRET is empty. Optional LLM drafts require server-side LLM_BASE_URL, LLM_API_KEY and LLM_MODEL.

## Docker

Run docker compose up --build. The provided Compose recipe exposes only 127.0.0.1:8040 and persists local records in a named volume. Do not change this to a public host bind without authentication, TLS and additional hardening.

## GitHub Pages

The Pages workflow publishes web/ only. Its fictional preview runs entirely in the visitor's browser; no actual leads, external messages or meetings are processed there.

## Production readiness

Add authentication, per-business tenants, RBAC, explicit consent evidence, encrypted backups, delivery integrations and receipts, queue workers, unsubscribe signals, data retention, SaaS monitoring and actual calendar confirmation before offering it as a production service.
