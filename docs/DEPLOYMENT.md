# Public Demo Deployment Guide

Relay is prepared for safe multi-visitor deployment via **Docker**, **isolated signed guest demo sessions**, **rate limits**, and **proxy/HTTPS configuration** — without automatically deploying or exposing anything externally.

## Required Environment Variables

| Variable | Recommended Value | Purpose |
|---|---|---|
| `RELAY_OPERATOR_USERNAME` | strong unique name | Admin operator account |
| `RELAY_OPERATOR_PASSWORD` | strong random secret | Admin operator password |
| `RELAY_PUBLIC_DEMO_MODE` | `true` | Enables **"Try Isolated Guest Demo"** (each visitor gets an independent SQLite sandbox) |
| `RELAY_SESSION_SECRET` | `python3 -c "import secrets; print(secrets.token_hex(32))"` | Signs `relay_guest` HMAC cookies stably across restarts |
| `RELAY_ALLOWED_HOSTS` | `relay.yourdomain.com,127.0.0.1` | Host header allowlist (`TrustedHostMiddleware`) |
| `RELAY_ALLOWED_ORIGINS` | `https://relay.yourdomain.com` | Allowed browser `Origin` values for state-changing requests |
| `RELAY_TRUST_PROXY_HEADERS` | `true` | Trusts `X-Forwarded-Proto` from reverse proxy/TLS terminator |
| `RELAY_COOKIE_SECURE` | `true` | Marks auth & guest cookies `Secure` under HTTPS |
| `RELAY_GUEST_TTL_SECONDS` | `3600` | Fixed guest session lifetime and automatic directory cleanup |
| `RELAY_MAX_GUEST_SESSIONS` | `50` | Bounds concurrent guest sandboxes on disk |
| `RELAY_LLM_PROVIDER` | `offline` | Keeps deterministic offline mode default (zero external API keys) |
| `RELAY_EXTERNAL_ALLOWED_HOSTS` | `127.0.0.1,localhost` | Restricts outbound HTTP agent callbacks to explicit allowlisted hosts |

Never commit `.env`, `.relay/`, or any private keys to Git.

Guest capacity is fail-closed: when `RELAY_MAX_GUEST_SESSIONS` is reached, a new guest receives HTTP `503` with `Retry-After` rather than evicting an active visitor. Public guests cannot configure or trigger external HTTP callbacks. Guest logout, expiry, and server shutdown cancel that guest's background tasks; the SSE stream also closes when its session expires.

The in-memory guest index makes this a single-worker deployment. Keep one application worker unless guest sessions and task ownership are moved to shared storage. A stable session secret preserves cookie signature validity across restarts, but the process-local session index is intentionally rebuilt.

## Health Check

```text
GET /api/v1/health
```
Returns HTTP `200` JSON with `status: "ok"`, `database: "connected"`, `public_demo_mode`, `active_guests`, and `ai_status`.

## Local Container Validation

```bash
docker compose config --quiet
docker compose up --build
```

## Remaining Manual Step to Deploy Publicly

Choose your container host (Fly.io, Render, Railway, or a TLS-fronted VPS), configure the environment variables above in the host's secret manager, point it at `backend/Dockerfile`, and approve the public deployment manually.
