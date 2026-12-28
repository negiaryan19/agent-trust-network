# Relay Security Model

## 1. Trust Assumptions & Boundaries

Relay is a **single-operator, single-process local simulation** designed for reproducible evaluation:

- Local agent private keys live inside `.relay/` (`0600` permissions, SHA-256 hashed filenames) and are excluded from Git and clean source archives.
- Private keys are never returned by API endpoints (`/api/v1/export`, `/api/v1/agents/{id}`, `/api/state`).
- Local operator approval simulates owner-to-agent binding; it does not establish external legal identity.
- Workspace APIs require a local operator session. Sessions are stored in process memory, expire after eight hours, and use HTTP-only, SameSite cookies.
- Externally enrolled agents (`/api/v1/agents/challenge` + `/enrol`) without an HTTP `endpoint_url` are marked `external_key: true` and excluded from automatic dispatch (`"external signing endpoint not connected"`). When `endpoint_url` is supplied, Relay enforces an explicit host allowlist (`RELAY_EXTERNAL_ALLOWED_HOSTS`, default `127.0.0.1,localhost`), SSRF/redirect/scheme/path checks, bounded response size, `±300s` timestamp windows, forbidden command/tool-key rejection, health checks, and a deterministic capability trial before discovery can select the separate-process agent (`backend/app/identity/external_client.py`).

## 2. Core Controls

| Control | Implementation | Threat Mitigated |
|---|---|---|
| Ed25519 identity & enrolment | `backend/app/identity/registration.py`, `key_manager.py` | Duplicate IDs, challenge replay, forged public keys, unapproved owners |
| Message & handoff verification | `backend/app/core/verification.py`, `backend/app/agents/agent_factory.py` | Impersonation, tampered payloads, duplicate message IDs, stale attempts, step-skipping schemas |
| Capability & permission RBAC | `backend/app/core/policy.py`, `discovery.py`, `identity/authorization.py` | Unauthorized tools, secondary-capability mismatch, missing permissions |
| Self-verification exclusion | `backend/app/core/orchestrator.py` (`exclude_self_of`) | Agents verifying their own proposals |
| Independent Auditor | `backend/app/agents/auditor_agent.py` (`AUDITOR_VECTOR`) | Bad work, `BK-17` conflicts, wrong capacity/equipment/slot, ranking violations, mixed fields, false `NO_FIT` |
| 11-Rule Review Validation | `backend/app/scenarios/fake_reviews.py` | Outsider praise (`Peer 1–3`), self-reviews, duplicates, wrong artifact refs, incomplete tasks, invalid signatures (signed body never mutated after signing) |
| Evidence-Only Reviews | `fake_reviews.py` (`+0` points) | Score inflation / praise farming |
| Idempotent Trust Engine | `backend/app/core/trust_engine.py`, `database.py` (`UNIQUE event_key`) | Double rewards on repeated approvals or retries |
| Loopback & Browser Hardening | `backend/app/main.py` (`TrustedHostMiddleware`, Origin check, CSP, `nosniff`, `no-store`) + React escaping | CSRF, host header attacks, XSS |
| Operator Authentication | `backend/app/auth.py`, `backend/app/routes/auth.py` | Unauthenticated access to workspace state and control endpoints |
| Signed Evidence Bundle & Offline Verifier | `backend/app/services/reporting.py`, `backend/app/identity/key_manager.py`, `scripts/verify_evidence.py` | Tampered payload (1-byte), forged manifest/artifact/enrolment signatures, replayed message IDs, altered trust scores, secret leaks, broken recovery chains |
| Key Versioning, Rotation & Probation | `backend/app/identity/registration.py`, `core/verification.py`, `core/discovery.py` | Compromised old keys (`Revoked credential`), cross-capability contamination during probation |
| Guest Isolation & Rate Limiting | `backend/app/session_manager.py`, `backend/app/rate_limit.py`, `backend/app/main.py` | Cross-visitor state leaks, tampered cookies, login/reset/scenario/enrolment abuse |
| Strict Request Validation | `backend/app/schemas/*.py` (Pydantic `extra="forbid"`) + non-Monday / evening-PM guards | Mass-assignment of scores, invalid days or AM/PM mismatches |
| Discovery metadata & external HTTP protocol | `backend/app/routes/a2a.py`, `backend/app/identity/external_client.py` | SSRF, redirects, oversized responses, forbidden command/tool keys, expired timestamps, untried/unhealthy remote agents, timeout/disconnect recovery |

## 3. Mandatory Attack Outcomes

1. **Identity Impersonation (`Copy` -> `Scout`)**: Rejected by normal `check_envelope()` with `Invalid signature`. `Scout` unchanged; `Copy` stays at `60` (blocked before workflow entry); incident recorded.
2. **Fake Reviews (`Peer 1–3`)**: `0/3` accepted, `3/3` rejected (`Reviewer did not participate`), `+0` reputation gain. `Peer 1–3` stay at `60`. Self-review rejected (`Self review`); valid control accepted once (`1/1`) with valid stored Ed25519 signature; repeat rejected (`duplicate_review`).
3. **Bad Work (`Proxy` -> `Lab A @ 09:00`)**: Identity passes (`Ed25519` valid), independent Auditor catches `BK-17`, proposal preserved as evidence, `Proxy` drops **`85 -> 55 (-30)`** (below `60`), excluded on retry, `Planner` automatically recovers `Lab B @ 09:00`.

## 4. Known Security Limitations
- The built-in `operator` / `relay-demo` account exists for the local hackathon demonstration. Set `RELAY_OPERATOR_USERNAME` and `RELAY_OPERATOR_PASSWORD` before any non-demo deployment.
- Sessions are intentionally process-local and end when the server restarts; there is no password reset or multi-user account administration.
- Collusion among legitimate participants inside the trust boundary is not fully prevented (though reviews grant `0` direct points).
- Local seeded handlers share one Python process; external HTTP agents run in separate OS processes.
- No external KMS/HSM or CA; optional hosted AI mode contacts only the configured provider endpoint.
- The discovery document is A2A-inspired metadata. Relay does not implement the complete A2A task/message protocol, and outbound assignment requests are not signed; returned work is signed and verified.
- Collusion and late-cheat endpoints are controlled, repeatable security demonstrations. They do not prove general collusion prevention for arbitrary agents or subjective tasks.
