# Review and validation report

## Final submission review - 28 December 2026

- **119 pytest cases passed** in 15.42 seconds, including four live socket/separate-process external-agent tests and nine release-review regressions.
- The release review covers fixed guest expiry, capacity without active-session eviction, guest callback restrictions, logout/expiry SSE closure, background-task cancellation, historical accepted-review signatures after key rotation, human approval gates in the late-cheat flow, Judge Mode rejection handling, and a combined five-scenario signed-evidence run that passes 10/10 verifier checks and Judge Mode 9/9.
- Production frontend build passed (`tsc -b && vite build`). Python dependencies passed `pip check`. `docker compose config --quiet` passed.
- Browser checks passed login, isolated guest creation, normal three-agent execution, the human approval gate, trust awards after approval, advanced scenario controls, and 390 px workspace width without horizontal overflow. No console errors were observed in the inspected pages.
- Docker image execution was unavailable because the local Docker daemon was stopped. Hosted LLM providers and a public deployment were not exercised. One upstream Starlette TestClient deprecation warning remains.

Older phase reports below are historical checkpoints; their `not yet implemented` lines describe the state at that checkpoint and are superseded by this final review.

## Phases 4, 5 & 6 — Advanced Attacks, Live SSE & Public Demo Readiness

- **110 pytest cases passed** (`103` prior + `7` new tests across `tests/test_advanced_attacks.py` and `tests/test_public_demo_and_sse.py`):
  - **Attack 4 (Collusion):** two legitimate approved identities sharing owner `Guild Alpha`, mutual praise `+0`, independent audit catches `BK-17`, `owner_diversity == 0.5`, `risk_level == "HIGH"`, honest residual limitation included.
  - **Attack 5 (Late Cheat & Key Rotation):** earns `+5` (`80 → 85`), cheats (`85 → 55`), unrelated `review` score untouched (`60`), `schedule` placed in `probation_capabilities` and excluded by discovery, recovers via `Planner` (`Lab B @ 09:00`), rotates Ed25519 key `v1 → v2`, rejects `v1`-signed messages (`"Revoked credential (old key version v1)"`), and rotated-session evidence bundle still passes offline `scripts/verify_evidence.py` (`10/10`).
  - **Manual key rotation:** `POST /api/v1/agents/planner/rotate-key` revokes `v1` and rejects old-key envelopes.
  - **Phase 5 SSE:** `GET /api/v1/stream` emits `text/event-stream` `event: state` JSON notifications; frontend prefers `EventSource` with automatic polling fallback.
  - **Phase 6 Guest Isolation:** `RELAY_PUBLIC_DEMO_MODE=true` isolates `guest_a`, `guest_b`, and primary operator SQLite sandboxes; tampered cookies return `401`; disabled by default (`403`); TTL cleanup deletes expired directories; rate limit returns `429`; `X-Forwarded-Proto: https` marks cookies `Secure` when `RELAY_TRUST_PROXY_HEADERS=true`.
- **Docker Compose config:** validated (`docker compose config --quiet`); image not built/deployed in this session.
- **Public hosting:** prepared locally (see [DEPLOYMENT.md](DEPLOYMENT.md)); deployment itself requires manual host credentials and explicit approval.

## Phase 3 — Signed Evidence Bundle & Offline Verifier

- **103 pytest cases passed** (`100` prior + `3` new tests in `tests/test_evidence_bundle.py`): full 10/10 offline CLI pass on a rich session (normal task, impersonation, fake/valid reviews, bad-work recovery), wrong `--expected-fingerprint` failure (exit non-zero), exact 1-byte payload tamper failure, altered trust score failure (both raw and re-signed manifest), replayed artifact detection, replaced manifest & artifact signatures, private-key-material leak detection, and broken recovery-chain detection.
- **Production frontend build passed** (`tsc -b && vite build`, `0` errors, `0` chunk warnings).
- **Phases 4–6 not yet implemented:** collusion + late-cheat/key-rotation attacks, SSE streaming, and per-visitor public guest isolation.

## Phase 2 — Real External Agent & A2A Discovery

- **100 pytest cases passed** (`86` prior + `14` new cases in `tests/test_external_agent.py`), including:
  - Public, sanitized A2A Agent Card at `/.well-known/agent-card.json`.
  - Strict endpoint SSRF validation (9 rejected URL patterns: `file://`, `ftp://`, URL credentials, query/fragment, `..` traversal, disallowed host, `169.254.169.254`, `0.0.0.0`).
  - Protocol rejections: invalid Ed25519 signature, forbidden `command` field, expired timestamp, mismatched/replayed message ID, oversized response (`> 2048` test limit), and HTTP `302` redirect block.
  - Real two-OS-process run (`examples/external_agent/agent.py` against `uvicorn` subprocess): discovers Agent Card, enrols via Ed25519 challenge-response, passes callback capability trial, executes a signed task across processes (`Lab B @ 09:00`), earns `+5` trust (`60 → 65`), detects disconnect on `/health` (`502`), detects slow-agent timeout (`--delay 2.5`), and honours quarantine.
  - Automatic timeout recovery to local `Planner` (`attempt 2`, `external_timeout` incident recorded, `health_ok: false`).
  - Operator Stop during an in-flight external HTTP request discards the late signed result.
- **Production frontend build passed** (`tsc -b && vite build`, `0` errors, `0` chunk warnings).
- **Phases 3–6 not yet implemented:** signed evidence manifest + `scripts/verify_evidence.py`, collusion + late-cheat/key-rotation attacks, SSE streaming, and per-visitor public guest isolation.

## Phase 1 — Judge Mode addition

- **86 pytest cases passed** (`78` baseline + `4` new Judge Mode cases in `tests/test_judge_mode.py` + `4` CodeRabbit-driven regression checks across `tests/test_auth.py` and `tests/test_regressions.py`) in isolated temporary SQLite directories.
- **CodeRabbit CLI review completed** (`--agent --uncommitted --include-untracked`, 49 files, 15 findings: 7 `major`, 8 `minor`): 11 confirmed issues fixed (UTF-8 `compare_digest` credential encoding, 10-attempt/60s failed-login rate limit returning `429`, `before noon` upper-bound handling, bare numeric age-range exclusion, `details > summary` dialog focus trap, mounted-dialog guard in `Modals.tsx`, `reset()` pending-action race guard in `useRelayState.ts`, demo env isolation and bounded wait in `test_judge_mode.py`, awaiting background worker in `test_regressions.py`, and removing the unavailable Phase 3 verifier instruction from `docs/COMPETITIVE-STRATEGY.md`); 4 `major` questions verified refuted in the full working tree (`Job.text` already `max_length=400`, `Registry.register` already accepts `synthetic_seed`, `App.tsx` already passes `busy` to `OverviewPage`/`AttacksPage`, and `App.tsx` already routes `"judge"` to `JudgeModePage`).
- **Production frontend build passed** (`tsc -b && vite build`, `0` errors, `0` chunk warnings).
- **Live headless Chrome CDP QA passed (`ok: true`)** across login (`operator` / `relay-demo`), Overview CTA (`Judge Mode (0/9)`), Trust Passport checkpoint, normal task to Step 5 human gate (confirmed zero trust awarded before approval), full browser reload persistence at `4/9`, explicit approval (`5/9`), impersonation (`6/9`), fake reviews (`7/9`), bad work + automatic recovery + explicit approval (`8/9`), sanitized evidence download (`9/9`, `100% verified`, `Attacks Contained 3/3`, `Fake Trust Gained 0`, honest Phase 3 note), Fresh Demo Reset back to `0/9`, desktop (`1440/1440`, zero horizontal overflow), and mobile (`390/390`, zero horizontal overflow), with `0` console errors and `0` HTTP `>= 400` responses.
- During browser QA, Step 8 auto-collapsed when `judge.current_step` advanced to Step 9 before the recovered proposal was approved; fixed so Step 8 remains `in_progress` until explicit human approval while `attacks_contained` still records `3/3`, and added inline `Approve Proposal` / `Reject` buttons in the active-task banner.
- **Phases 2–6 not yet implemented:** external HTTP agent execution, signed evidence manifest + `scripts/verify_evidence.py`, collusion + late-cheat/key-rotation attacks, SSE streaming, and per-visitor public guest isolation.

## Prior review (baseline)

The review covered backend routes, orchestration, persistence, scheduling and intent extraction, existing identity-library integration, frontend state and interaction flows, all six pages, setup scripts, and container configuration. It is not a guarantee that every possible defect has been eliminated.

- **78 pytest cases passed** in isolated temporary SQLite directories. The original suite had 33 cases; the expanded suite now covers repaired behavior and operator authentication.
- **Production frontend build passed** (`tsc -b && vite build`), with no TypeScript errors.
- **Python dependency consistency passed** (`pip check`).
- **Shell syntax passed** for `run.sh`, `scripts/run.sh`, and `scripts/setup.sh`.
- **Docker Compose configuration validated** with `docker compose config --quiet`. The image was not built or run.

### Repaired backend behavior

- Structured and natural task bodies receive standard HTTP 422 validation responses and appear in OpenAPI. Unknown task stepping returns 404.
- Natural requests preserve weekend, student-count, time-window, and long-text constraints. Unsupported requests ask for clarification. Both compact ranges and minute boundaries respect complete one-hour slots.
- An LLM cannot replace explicit numeric counts or supported time windows with conflicting extracted values; empty LLM slot lists require clarification.
- Worker execution failures release assignments, stopped/reset sessions discard late work, and shutdown stops running tasks.
- Empty approval bodies record an approval reason rather than a stop reason.
- Malformed enrollment input returns a client error. Locally registered agents are distinguished from seed identities; review permissions are deduplicated.
- Network health reflects eligible workers for every required capability.
- `/docs` is now a read-only, offline OpenAPI reference, with `/openapi.json` available for API clients. The former CDN-based documentation was incompatible with the app's existing content policy.
- Local operator authentication protects workspace APIs with server-side eight-hour sessions and HTTP-only, SameSite cookies. Invalid credentials, logout revocation, Origin enforcement, and optional test-mode bypass are covered by tests.

### Interface and workflow improvements

- Redesigned overview with a request composer, visual agent workflow, clearer metrics, and useful empty states.
- Consistent page introductions across overview, workspace, network, directory, safety sandbox, and audit history.
- Responsive workspace columns, mobile navigation, visible connection/action feedback, and clearer scenario progress.
- Modal focus containment, Escape dismissal, focus restoration, form labels, and reduced-motion support.
- Failed registration/rejection/reset requests preserve the dialog instead of closing immediately.
- Stale polling responses cannot overwrite a newer action refresh; Stop remains available while another action is pending.
- Browser navigation preserves history. Vite preserves Host/Origin and supports a configurable backend port.
- A dedicated responsive login page provides demo access, configurable credentials, session-expiry handling, and sidebar sign-out.

### Browser checks performed

The Codex in-app browser exercised the isolated local preview at desktop and narrow widths:

- Natural request launch through the Vite proxy → independently verified Lab B at 09:00 → approval → Scout 89, Planner 85, Auditor 96.
- Duplicate registration shows the server error and keeps entered form values.
- Escape closes the registration dialog and restores focus to its trigger.
- Mobile directory and workspace have no horizontal document overflow at the observed narrow viewport.
- Production-build bad-work run: Proxy's Lab A proposal conflicts with BK-17, trust falls 85 → 55, Planner recovers Lab B at 09:00, and human approval succeeds.
- The live network displays the rejected and recovery-retry edges without horizontal overflow at the observed 590px viewport.
- A final API rehearsal verifies 0/3 outsider reviews accepted, 1 valid participant review accepted, duplicate review rejected, audit/export output, and the offline API reference.
- Browser access became unavailable before the last audit-page visual check. Final scenario-label and navigation adjustments were type-checked and built; they were not visually rechecked afterward.
- Browser access was also unavailable for a fresh login-page screenshot. The production HTTP flow was exercised directly: guest blocked → valid login → workspace available → logout → guest blocked.

### Packaging

Setup uses the npm lockfile. Run scripts rebuild stale frontend sources. Docker context excludes local state, keys, environment files, dependencies, and build output. Compose forwards optional provider settings.

### Remaining validation limits

- One existing Starlette deprecation warning remains: its TestClient warns about the installed `httpx` adapter. Tests pass; dependency migration was not mixed into this review.
- No live hosted LLM or Ollama call was made in this review. Provider extraction and fallback behavior are tested with mocks.
- No Docker image execution, real external agents, multi-process deployment, or load testing was performed.
- Test browser sessions use disposable state; the operator's `.relay/` data is untouched.

Implementation references: [FastAPI request validation](https://fastapi.tiangolo.com/tutorial/handling-errors/) and [Vite proxy configuration](https://vite.dev/config/server-options.html#server-proxy).
