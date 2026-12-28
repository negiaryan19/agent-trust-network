# Requirements Checklist (Official Dumroo Problem 2 PDF + Master Plan)

| Requirement | Implementation File(s) | Test(s) | Demo Step | Status |
|---|---|---|---|---|
| Local operator login + protected API + logout | `backend/app/auth.py`, `backend/app/routes/auth.py`, `frontend/src/pages/LoginPage.tsx` | `test_auth.py` | Sign in -> workspace -> sidebar sign out | Done |
| Phase 1: Guided 9-step Judge Mode + competition scorecard | `backend/app/services/judge_service.py`, `backend/app/routes/judge.py`, `frontend/src/pages/JudgeModePage.tsx` | `test_judge_mode.py`, headless Chrome CDP QA (`ok: true`) | Overview -> `Judge Mode (0/9)` | Done |
| Phase 2: discovery metadata + real separate-process signed-response HTTP agent | `backend/app/routes/a2a.py`, `backend/app/identity/external_client.py`, `examples/external_agent/agent.py` | `test_external_agent.py` (14 tests incl. live two-process run) | `/.well-known/agent-card.json` + Agent Directory -> Trust Passport | Done (custom HTTP; not full A2A) |
| Phase 3: Signed evidence bundle + offline `scripts/verify_evidence.py` | `backend/app/services/reporting.py`, `backend/app/identity/key_manager.py`, `scripts/verify_evidence.py` | `test_evidence_bundle.py` (incl. 1-byte tamper, replay, score, secret checks) | Judge Mode Step 9 + `python3 scripts/verify_evidence.py` | Done |
| Phase 4: Attack 4 (Collusion) + Attack 5 (Late Cheat & Key Rotation/Revocation) | `backend/app/scenarios/{collusion,late_cheat}.py`, `backend/app/identity/registration.py`, `backend/app/core/verification.py` | `test_advanced_attacks.py` (incl. offline verifier on rotated keys) | Attack Lab & Judge Mode bonus panel | Done |
| Phase 5: SSE live state stream + scorecard polish | `backend/app/routes/audit.py` (`/api/v1/stream`), `frontend/src/hooks/useRelayState.ts` | `test_public_demo_and_sse.py` | Sidebar `Live SSE` indicator + Overview KPI | Done |
| Phase 6: Public demo readiness (isolated guest sessions, TTL cleanup, rate limits, proxy/HTTPS config) | `backend/app/session_manager.py`, `backend/app/rate_limit.py`, `docker-compose.yml`, `docs/DEPLOYMENT.md` | `test_public_demo_and_sse.py` | `RELAY_PUBLIC_DEMO_MODE=true` -> Guest button | Prepared (public deploy requires manual approval) |
| 1. Agent profiles (skills, owner, permissions) | `backend/app/identity/`, `backend/app/routes/agents.py`, `frontend/src/pages/AgentsPage.tsx` | `test_registration.py` | Agent Directory -> Trust Passport | Done |
| 2. Discovery without human choosing | `backend/app/core/discovery.py`, `backend/app/routes/discovery.py` | `test_discovery.py` | Timeline modal / Live Network Sandbox | Done |
| 3. Teamwork (3+ legitimate agents on one real task) | `backend/app/agents/`, `backend/app/core/orchestrator.py` | `test_collaboration.py`, `test_api.py` | Overview -> Launch agents | Done |
| 4. Trust (gain/lose, capability-specific, hard to cheat) | `backend/app/core/trust_engine.py`, `backend/app/database.py` | `test_trust.py` | Trust Impact & Audit -> Trust Events | Done |
| 5. Human control (inspect, reject, stop anytime, quarantine) | `backend/app/core/orchestrator.py`, `backend/app/routes/approvals.py` | `test_human_control.py`, `test_api.py` | Step Mode -> Stop -> Refresh | Done |
| Bonus feature + origin explained | **Trust Passports** + **Automatic Recovery** (`TrustPassportDrawer.tsx`, `AgentGraph.tsx`) | `test_bad_work.py`, `test_recovery.py`, Chrome QA | Click node / `[bad-work]` graph | Done |
| Attack 1: Impersonation (try, response, reputation) | `backend/app/scenarios/impersonation.py` | `test_impersonation.py` | Attack Lab -> Run Impersonation | Done |
| Attack 2: Fake reviews + self-review + valid/duplicate | `backend/app/scenarios/fake_reviews.py` | `test_fake_reviews.py` | Attack Lab -> Fake / Valid / Sandbox | Done |
| Attack 3: Bad work (`BK-17`, `85->55`) + recovery | `backend/app/agents/agent_factory.py`, `backend/app/core/recovery.py` | `test_bad_work.py`, `test_recovery.py` | Attack Lab -> Bad Work + Recovery | Done |
| Dual-mode AI (Offline TF-IDF + optional validated LLM) | `backend/app/ai/*` | `test_collaboration.py` + live Ollama `qwen2.5:1.5b` run | Overview badge & Preview | Done (hosted API mock-only) |
| All 7 cases (`R1`–`R7`) | `data/*.json`, `tests/expected_results.json` | `test_collaboration.py` | Task Workspace -> Load Sample | Done |
| 6-page React + Vite + TS + Tailwind + React Flow + Recharts + Motion UI | `frontend/src/*` | `npm run build` + headless Chrome QA (`ok: true`) | `http://127.0.0.1:8005` | Done |
| Setup & run docs + one-page report + honest AI log | `README.md`, `docs/ONE-PAGE.md`, `docs/AI-USAGE-LOG.md`, `docs/DEMO.md`, `scripts/*` | Verified against current file tree | Repo root & `docs/` | Done |
| Rules: test data only, no real outreach/money, no keys/passwords | `data/*.json`, `.gitignore`, secret scan | Verified clean | PR #1 & ZIP | Done |
| Release review | `tests/test_release_review.py` | 119 pytest cases pass, including full scenario/evidence run, fixed guest expiry/capacity, callback restrictions, and SSE logout | CI/local | Done |
| Clean source ZIP (no `.venv`, `.relay`, `node_modules`, keys, DBs) | `dist/relay-reviewed-source.zip` | Regenerated from final reviewed tree | Local `dist/` | Done |
| Optional: `docker compose up --build` | `docker-compose.yml`, `backend/Dockerfile` | Not run (Docker unverified) | — | Optional / unverified |
| Submission: public repository, proposal, resume, video link, form | Submission package | — | Dumroo form | Video/link and final form submission pending |
