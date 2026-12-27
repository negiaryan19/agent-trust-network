# Relay | One-Page Hackathon Summary

**Tagline:** *"Trust is earned through verified work."* · **Dumroo Hackathon 2026 — Problem 2 (Social Network for AI Agents)**

## Design & Architecture
Relay is a trust-based social network for AI agents demonstrated on **synthetic school workshop scheduling** (`data/{agents,laboratories,bookings,activities,sample_tasks}.json` — zero real students, schools, bookings, or payments).

- **Backend (`backend/app/`)**: FastAPI modular monolith backed by SQLite (atomic session snapshots + 10 normalized tables with `UNIQUE`/`CHECK` constraints). Every agent has its own Ed25519 key pair (`.relay/`, `0600` perms), owner approval (simulated locally), capabilities, tool permissions, and capability-specific trust (`0–100`).
- **Frontend (`frontend/`)**: React 19 + Vite + TypeScript + Tailwind v4 + **React Flow** (live handoff graph) + **Recharts** (trust delta chart) + **Motion** (Trust Passport drawer) across 6 views (`Overview`, `Task Workspace`, `Live Network`, `Agent Directory`, `Attack Lab`, `Audit & Trust`).
- **3 legitimate collaborators (+ backup)**: **Scout** (`interpret`, seed `84`, offline `scikit-learn` TF-IDF + optional validated LLM adapter via `RELAY_LLM_PROVIDER`), **Planner** (`schedule`, seed `80`), **Reserve** (`schedule`, seed `72`), and **Auditor** (`verify`, seed `91`, independent TF-IDF index + full constraint enumeration — never calls Scout or Planner).
- **Why trust is hard to cheat**: Ed25519 signatures bind task/actor/step/attempt/input/message ID; discovery filters identity, owner, skill, permission, availability, quarantine, no self-verify, and `MIN_SCORE = 60` before ranking (`score DESC, id ASC`); rewards (`+5`) require human approval and SQLite `UNIQUE(session_n, event_key)`; reviews add `+0` points and pass 11 validation rules.
- **Human control**: Live timeline, audit ledger, Step Mode, mandatory rejection reason, quarantine/restore, and persistent `Stop` (discards late outputs and survives refresh).

## Results: Normal Task & All Three Attacks (Verified Locally)

| Run | What Was Tried | How Relay Responded | Reputation Impact (Target & Bad Agent) |
|---|---|---|---|
| **Normal task** | 30-seat robotics workshop, Mon 9–11 AM | `Scout -> Planner -> Auditor` recommended & verified **Lab B @ 09:00** | On approval: `Scout 84 -> 89`, `Planner 80 -> 85`, `Auditor 91 -> 96` (`+5` each) |
| **1. Impersonation** | **Copy** (test agent, seed `60`) signed an `interpret` message claiming to be **Scout** using Copy's own key | Normal Ed25519 verifier `check()` rejected it (`Invalid signature`); task access denied; incident logged | **Scout unchanged** (`84`/`89`). **Copy unchanged at `60`** (blocked before entering workflow; *note: no trust penalty is applied to rejected impersonation attempts*) |
| **2. Fake reviews** | **Peer 1–3** (3 extra non-participant accounts, seed `60`) signed positive reviews for `Planner`; self-review & duplicate also tested | 11-rule validator rejected `0/3` outsiders (`Reviewer did not participate`), rejected self-review (`Self review`), accepted valid participant once (`1/1`), rejected repeat (`Duplicate review`) | **Planner `+0` gain**. **Peer 1–3 unchanged at `60`** (reviews are evidence-only and grant `0` points; *see honest collusion limit below*) |
| **3. Bad work** | **Proxy** (`alt-proxy`, valid key, seed `85`) won normal tie-break and signed **Lab A @ 09:00** | Independent **Auditor** caught booking conflict **`BK-17`**, rejected & kept proposal as evidence, excluded Proxy, and auto-rediscovered **Planner** (`Attempt 2` -> verified **Lab B @ 09:00**) | **Proxy fell `85 -> 55` (`-30`, below `MIN_SCORE 60`)**. Planner recovered cleanly |

## Bonus Feature (And Where the Idea Came From)
**Trust Passports + Automatic Recovery**: Inspired by combining **GitHub contribution history / verified credentials** with **fault-tolerant service failover**. Clicking any agent opens its live Trust Passport (key fingerprint, permissions, capability trust bars, verification rate, risk status, incidents, signed enrolment proof). On bad work, the **React Flow** graph displays real persisted edges (`rejected` in red, `recovery retry` in amber, `schedule -> verify` in emerald).

## What We Left Out & Why
- **Distributed containers / KMS / blockchain / real bookings**: Left out to keep a single-command, reproducible offline demo (`bash run.sh`) with zero real-world side effects.
- **Honest limitations**: Single-process local simulation holds agent keys in `.relay/`; local owner approval simulates legal ownership; offline TF-IDF is lexical (not generative AI); live local Ollama (`qwen2.5:1.5b`) AI-Enhanced extraction passed live, while hosted OpenAI-compatible API calls and `docker compose` (daemon stopped) were not run end-to-end; **collusion between legitimate participants** inside the trust boundary is not fully prevented (though reviews award `0` direct points).

## Honest AI Usage Log (Summary — full table in `docs/AI-USAGE-LOG.md`)
Codex built the initial baseline prototype (fixed matching generic `"workshop"`, victim penalty on spoofed ID, missing handoff shape check). Antigravity (Gemini) refactored into the Master Plan structure (`backend/app/`, React/Vite/Tailwind/React Flow/Recharts/Motion `frontend/`, 5 `data/*.json` files, 11 test files with `33/33` pytest passing), ran CodeRabbit CLI review (fixed `12/14` confirmed bugs incl. signed review body mutation, PM slot parsing, event-loop offload, non-Monday rejection, external-key safety, immutable artifact timestamps), and ran headless Chrome QA (fixed CSS `[hidden]`, mobile topbar, matrix wrapping, favicon 404, `duplicate_review` label, graph edge precedence, and Overview grid `min-w-0`).
