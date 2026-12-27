# Requirements Checklist (Dumroo Problem 2)

| Requirement | Implementation File(s) | Test(s) | Demo Step | Status |
|---|---|---|---|---|
| Agent registration (Ed25519 challenge-response, no dupes, no challenge reuse) | `relay/identity.py`, `relay/app.py` (`/api/v1/agents/register`, `/challenge`, `/enrol`) | `test_identity`, `test_v1_challenge_response_enrolment_and_security` | Agent Directory -> `+ Register Agent` | Done |
| Capability & permission model (enforced in backend) | `relay/policy.py`, `relay/identity.py`, `relay/workflow.py` | `test_self_verification_and_permission_enforcement`, `test_rank` | Trust Passport drawer | Done |
| Automatic dynamic discovery + explanation | `relay/identity.py` (`discover`), `relay/app.py` (`/discovery/search`) | `test_rank`, `test_bad_work`, `test_v1_full_endpoints...` | Timeline event modal / Live Network Discovery Sandbox | Done |
| >= 3 legitimate agents collaborating (Scout, Planner, Auditor + Reserve) | `relay/agents.py`, `relay/workflow.py`, `relay/policy.py` | `test_fixture`, `test_api`, `test_background` | Overview -> Launch Collaborating Agents | Done |
| Independent Auditor (separate TF-IDF + enumeration, no self-verify) | `relay/agents.py` (`audit`, `AUDITOR_VECTOR`), `relay/workflow.py` | `test_independent_checks`, `test_audit_structured_conflicts_and_mixed_fields` | Verification Evidence panel | Done |
| Dual-mode AI (Offline TF-IDF default + optional validated LLM adapter) | `relay/ai.py`, `relay/agents.py` | `test_offline_natural_language_extraction`, `test_ai_enhanced_fallback_on_malformed_llm` | Overview badge & Preview Intent Extraction | Done |
| All 7 scheduling fixture cases (`R1`–`R7`) | `data/labs.json`, `relay/agents.py` | `test_fixture[R1..R7]` (`tests/expected.json`) | Task Workspace -> `Load R1–R7 Sample` | Done |
| Signed handoffs, replay/tamper/handoff-shape protection | `relay/identity.py`, `relay/workflow.py`, `relay/agents.py` | `test_signature_replay`, `test_unexpected_handoff` | Click any event in Timeline | Done |
| Evidence-based capability trust (idempotent, clamped `0–100`) | `relay/workflow.py` (`change`), `relay/store.py` (`UNIQUE event_key`) | `test_reputation_and_feedback`, `test_sqlite_normalized_tables_and_unique_constraints` | Trust Impact panel & Audit -> Trust Events | Done |
| Original Feature: Trust Passport | `relay/app.py` (`_passport`), `relay/static/app.js` | `test_v1_full_endpoints...`, headless Chrome QA | Click any agent node or card | Done |
| Attack 1: Identity Impersonation (`Copy` -> `Scout`) | `relay/scenarios.py`, `relay/workflow.py` (`check`) | `test_impersonation` | Attack Lab -> Run Impersonation Attack | Done |
| Attack 2: Fake Reviews (`Peer 1–3`) + Valid + Duplicate + Self/Mismatch | `relay/scenarios.py` (`review`, `submit_review`) | `test_reputation_and_feedback`, `test_v1_full_endpoints...` | Attack Lab -> Fake / Valid / Custom Sandbox | Done |
| Attack 3: Bad Work (`Proxy` -> `Lab A 09:00` / `BK-17`, `85->55`) | `relay/agents.py` (`fault`), `relay/workflow.py` | `test_bad_work`, `test_background` | Attack Lab -> Run Bad Work + Recovery | Done |
| Original Feature: Automatic Recovery (max 1 retry) | `relay/workflow.py` (`receive`), `relay/policy.py` (`MAX_RETRIES`) | `test_bad_work`, `test_exhaust_recovery` | Task Workspace + Live Network (`[bad-work]`) | Done |
| Human controls: Approve, Reject with reason, Stop (persists across reload), Step mode, Quarantine/Restore | `relay/workflow.py`, `relay/app.py`, `relay/static/app.js` | `test_late_result`, `test_api`, `test_restart`, `test_v1_full_endpoints...`, Chrome QA | Workspace & Agent Directory | Done |
| Persistent SQLite storage (atomic snapshots + normalized tables + migration) | `relay/store.py` | `test_sqlite_normalized_tables_and_unique_constraints`, `test_legacy_snapshot_migration`, `test_restart` | Refresh browser / `/api/v1/sessions` | Done |
| 6-page console UI, responsive (`1440`/`1366`/`390`), zero console/HTTP errors | `relay/static/*` | Headless Chrome QA (`ok: true`, 0 console errors, 0 404s, 0 overflow) | Open `http://127.0.0.1:8000` | Done |
| Documentation & honest AI log | `README.md`, `docs/*.md` | Reviewed against code & actual test outputs | Repository root & `docs/` | Done |
| Clean source ZIP (no `.venv`, `.relay`, keys, DBs, `.git`) | `dist/relay-clean-source.zip` | Verified with `unzip -l` (42 files, 106 KB) | Local `dist/` folder | Done |
| Optional: Live Ollama / hosted LLM verification | `relay/ai.py` | Mocked fallback tested only | Not required for offline demo | Partial (mock-verified) |
| Optional: Docker Compose | Not added | — | Local `bash run.sh` verified | Intentionally omitted |
