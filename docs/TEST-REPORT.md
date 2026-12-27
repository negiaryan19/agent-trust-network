# Test Report (Master Plan Layout)

**Environment:** macOS (arm64), Python `3.12.12`, Node `v24.15.0`, npm `11.12.1`, Vite `7.3.8`, Google Chrome (headless CDP), isolated temp SQLite directories.

## 1. Frontend Build
```bash
cd frontend && npm run build
```
**Result:** `tsc -b && vite build` exited `0` (`2707 modules transformed`, zero TypeScript errors, zero chunk-size warnings after `manualChunks` splitting into `vendor-flow`, `vendor-charts`, `vendor-motion`, and `index`).

## 2. Automated Pytest Suite (11 Test Files)
```bash
.venv/bin/python -m pytest -v
```
**Result:** **33 passed, 0 failed** in `0.58s` (1 non-blocking Starlette deprecation warning on `httpx` vs `httpx2`).

| File | Tests | Focus |
|---|---|---|
| `tests/test_registration.py` | 2 | Challenge-response enrolment, duplicate/altered rejection, 2-step `/api/v1/agents/challenge` + `/enrol` (`external_key=True`), deepcopy safety |
| `tests/test_identity.py` | 2 | Enrolment signatures, tampering, replay/duplicate message, wrong assignment, unexpected handoff rejection |
| `tests/test_discovery.py` | 2 | Ranking, self-verify exclusion, secondary `review` capability matching, quarantine, missing permissions, external-key exclusion |
| `tests/test_collaboration.py` | 15 | All 7 synthetic cases (`R1`–`R7` via `expected_results.json`), `Reserve` parity, 6 independent Auditor rejections, `BK-17` conflict + mixed fields + false `NO_FIT`, NL extraction, evening PM clarification, malformed Ollama/OpenAI envelope fallback |
| `tests/test_trust.py` | 3 | Capability trust isolation & reward idempotency, SQLite `UNIQUE` constraints + immutable artifact `created_at`, legacy 2-column snapshot migration |
| `tests/test_impersonation.py` | 1 | `Copy -> Scout` rejected with `Invalid signature`, victim unchanged, incident recorded |
| `tests/test_fake_reviews.py` | 1 | `Peer 1–3` rejected (`0/3`), valid review accepted with cryptographically valid stored signature, duplicate (`duplicate_review`), self-review, wrong artifact |
| `tests/test_bad_work.py` | 1 | `Proxy` wins tie at `85`, `BK-17` conflict caught, `85 -> 55`, `Planner` recovers `Lab B @ 09:00` |
| `tests/test_recovery.py` | 1 | Retry exhaustion (`MAX_RETRIES = 1`) halts cleanly as `FAILED` |
| `tests/test_human_control.py` | 3 | Late result discarded after `Stop` or `Quarantine`, restart marks `RUNNING` tasks `STOPPED` |
| `tests/test_api.py` | 2 | Legacy `/api/*` + background recovery + full `/api/v1/*` validation, evening/Tuesday `409`, CSRF `403`, `404`, Step/Stop, reviews, quarantine/restore, audit/incidents/trust-events/export/sessions |

## 3. Live Headless Chrome QA (`http://127.0.0.1:8041`)
- **Result:** Exit code `0`, **`ok: true`**, `errors: []`, `httpFails: []`, `overflow1440: false`, `mobileOverflow: false`.
- Visually verified screenshots for **Overview** (with Recharts bar chart after `min-w-0` grid fix), **Task Workspace** (Lab Schedule Matrix, Auditor checks, approval), **Attack Lab** (all 3 scenarios + valid/duplicate review), **Live Network** (React Flow red `rejected`, animated amber `recovery retry`, emerald `schedule -> verify`), and **Agent Directory + Motion Trust Passport Drawer**.

## 4. Live AI-Enhanced Mode Verification (Local Ollama)
```bash
RELAY_LLM_PROVIDER=ollama RELAY_LLM_MODEL=qwen2.5:1.5b .venv/bin/python -c "..."
```
**Result:** **Passed live** against local Ollama `qwen2.5:1.5b` (`warnings: []`, strict Pydantic validation passed): extracted `text="Robotics Workshop"`, `seats=30`, `allowed=["09:00", "10:00"]`, `day="Monday"`, `mode="ai_enhanced"`, then `Scout` matched `activity="robotics"` (`similarity=0.378`).

## 5. Known Unverified Items
- `docker compose up --build` (Docker CLI is installed, but the Docker daemon was stopped during this session).
- Live hosted OpenAI-compatible API calls (mocked envelope & fallback paths verified only).
- Chrome DevTools MCP attachment (`DevToolsActivePort` missing; headless Chrome CDP used instead).
