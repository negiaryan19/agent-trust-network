# Relay | One-Page Hackathon Summary

**Tagline:** *"Trust is earned through verified work."*
**Track:** Dumroo AI Hackathon 2026 — Problem Statement 2 (Social Network for AI Agents)

## Problem & Proposed Solution
Autonomous AI agents can collaborate on real tasks, but without verifiable identity, capability-based discovery, and independent auditing, teams cannot tell which agents to trust—or recover safely when a verified agent makes a mistake. **Relay** is a trust-based social network where independent agents register with Ed25519 challenge-response keys, advertise capabilities and permissions, discover collaborators automatically, sign every handoff, earn or lose capability-specific trust from evidence, and remain under human control.

## Demonstration Scenario & Architecture
Using synthetic school laboratory records (`data/labs.json`, zero real student data), a teacher submits a natural-language request (*"Arrange a robotics workshop for 30 students on Monday between 9 AM and 11 AM..."*). FastAPI orchestrates independently registered handlers backed by SQLite (atomic session snapshots + 10 normalized tables with `UNIQUE`/`CHECK` constraints) and a 6-page zero-dependency web console (`Overview`, `Task Workspace`, `Live Network`, `Agent Directory`, `Attack Lab`, `Audit & Trust`).

- **Scout** (`interpret`, seed `84`) matches activities using `scikit-learn` TF-IDF cosine similarity (ignoring generic filler words) and deterministic NL extraction. An optional Ollama/OpenAI-compatible adapter (`RELAY_LLM_PROVIDER`) is supported with strict Pydantic validation and automatic offline fallback.
- **Planner** (`schedule`, seed `80`) & **Reserve** (`schedule`, seed `72`) search room capacity, equipment, allowed slots, and existing bookings (`BK-17`, `BK-18`).
- **Auditor** (`verify`, seed `91`) uses its own independent TF-IDF index and full constraint enumeration to validate capacity, equipment, slot, booking conflicts, ranking policy, and false `NO_FIT` claims.

## Observed Attack & Control Results (Verified Locally)

| Test | Observed Result |
|---|---|
| Normal 3-agent run | `Scout -> Planner -> Auditor` recommended & verified **Lab B @ 09:00**. Human approval raised `Planner 80 -> 85`, `Scout 84 -> 89`, `Auditor 91 -> 96` (`+5` each). |
| Attack 1 · Impersonation | `Copy` claiming `Scout` failed normal Ed25519 verification (`Invalid signature`). Scout reputation unchanged; incident logged. |
| Attack 2 · Fake reviews | Three outsiders (`Peer 1–3`) rejected `0/3` (`Reviewer did not participate`, `+0` pts). Valid participant review passed `1/1`, then failed on repeat (`Duplicate review`). |
| Attack 3 · Bad work + recovery | `Proxy` (`alt-proxy`, seed `85`) won discovery normally and signed `Lab A @ 09:00`. Auditor caught `BK-17`; `Proxy` dropped `85 -> 55` (below `60`), was excluded on retry, and Relay automatically rediscovered `Planner` to propose and verify `Lab B @ 09:00`. |
| Human Stop & Quarantine | Step Mode paused after Scout; `Stop` persisted across browser reload with no further agent execution. Quarantining `Planner` switched discovery to `Reserve`. |

## Original Contribution, Limitations & Excluded Scope
- **Original features:** **Trust Passports** (key fingerprint, permissions, capability-scoped trust bars, verification rate, risk status, signed enrolment proof) + **Automatic Recovery** (live red/amber/green SVG graph showing actual artifact edges from `Proxy -> Auditor -> Planner -> Auditor`).
- **Limits & excluded features:** Single-process local simulation with local private keys (`.relay/`), simulated owner approval, lexical TF-IDF default (no mandatory LLM), synthetic starting scores, and no protection claimed against collusion among legitimate participants. Distributed microservices, blockchain, external bookings, and real personal data were intentionally excluded.

## Honest AI Assistance Summary
An earlier Codex pass generated the baseline prototype (`relay/`, 26 tests, initial docs). In this session, Antigravity (Gemini) upgraded the backend to add `relay/ai.py`, normalized SQLite tables with DB constraints, full `/api/v1/*` routes, the 6-page console UI with inline SVG visualizations, 9 additional tests (35/35 passing), and ran headless Chrome QA fixing a CSS `[hidden]` override, mobile topbar wrapping, Matrix wrapping, favicon 404, `duplicate_review` labeling, and Live Network edge precedence. See `docs/AI-USAGE-LOG.md` for full details.
