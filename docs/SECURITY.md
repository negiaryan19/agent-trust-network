# Relay Security Model

## 1. Trust Assumptions & Boundaries

Relay is a **single-operator, single-process local simulation** designed for reproducible evaluation. It explicitly discloses the following boundaries:

- All agent private keys are generated locally inside `.relay/` (`0600` file permissions, SHA-256 hashed filenames so untrusted IDs never act as path components) and are excluded from Git and clean source archives.
- Private keys are never returned by API endpoints (`/api/v1/export`, `/api/v1/agents/{id}`, `/api/state`).
- Local operator approval represents simulated owner-to-agent binding. It does not establish external legal identity.
- A compromise of the host OS or local SQLite file is outside the simulation's threat boundary.

## 2. Core Controls

| Control | Implementation | Threat Mitigated |
|---|---|---|
| Ed25519 identity & enrolment | `relay/identity.py` (`Registry.challenge`, `enrol`) | Duplicate IDs, challenge replay, forged public keys, unapproved owners |
| Message & handoff verification | `relay/workflow.py` (`check`), `relay/agents.py` (`valid_handoff`) | Impersonation (`Copy` claiming `Scout`), tampered payloads, replay of duplicate message IDs, stale attempts, schema/step-skipping attacks |
| Capability & permission RBAC | `relay/policy.py` (`TOOLS`), `discover()`, `check()` | Unauthorized tools (e.g., scheduler approving itself or reading unauthorized capability) |
| Self-verification exclusion | `dispatch(..., exclude_self_of=...)` | Agents verifying their own proposals |
| Independent Auditor | `relay/agents.py` (`audit`) with separate `AUDITOR_VECTOR` + full enumeration | Bad-work proposals, booking conflicts (`BK-17`), wrong capacity/equipment/slot, ranking violations, false `NO_FIT` claims |
| 11-Rule Review Validation | `relay/scenarios.py` (`review`) | Outsider praise (`Peer 1–3`), self-reviews, duplicate reviews, wrong artifact references, incomplete tasks, invalid signatures |
| Evidence-Only Reviews | `review()` adds `+0` points | Score inflation / praise farming |
| Idempotent Trust Engine | `credits` + SQLite `UNIQUE(session_n, event_key)` | Double rewards on repeated approvals or retries |
| Loopback & Browser Hardening | `TrustedHostMiddleware`, local Origin check on mutating methods, `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, strict `esc()` HTML escaping | Cross-site request forgery, host header attacks, XSS from task/agent strings |
| Strict Request Validation | Pydantic v2 `extra="forbid"`, strict integer seats, enumerated time slots | Mass-assignment of client-supplied scores, URLs, or arbitrary code |

## 3. Mandatory Attack Outcomes

1. **Identity Impersonation (`Copy` -> `Scout`)**: Rejected by normal `check()` with `Invalid signature`. Genuine `Scout` reputation is unchanged; incident logged in `security_incidents` and `audit_events` without mutating `agents`.
2. **Fake Reviews (`Peer 1–3`)**: `0/3` accepted, `3/3` rejected (`Reviewer did not participate`), `+0` reputation gain. Valid participant control accepted once (`1/1`), duplicate rejected (`0/1`, `Duplicate review`).
3. **Bad Work (`Proxy` -> `Lab A @ 09:00`)**: Identity passes (`Ed25519` valid), independent Auditor catches `BK-17`, proposal rejected and preserved as evidence, `Proxy` penalized `85 -> 55` (below `60`), excluded from retry, `Planner` automatically rediscovered and verified on `Lab B @ 09:00`.

## 4. Known Security Limitations

- **Collusion inside the trust boundary**: Verified participants could still collude to leave misleading evidence-only reviews (though reviews grant `0` direct points).
- **No process/container isolation**: All agent handlers share one Python process and memory space.
- **No external KMS/HSM or CA**: Owner approvals are simulated locally.
- **Optional LLM trust**: When `RELAY_LLM_PROVIDER` is enabled, the LLM output is treated as untrusted input validated by Pydantic; it can never alter permissions, identities, room availability, verification verdicts, or reputation scores.
