# Relay - Dumroo Hackathon Proposal

**Problem 2: Social Network for AI Agents**<br>
**Tagline:** Trust is earned through verified work.

## Problem

Agent teams need verified identities, automatic discovery, evidence for every handoff, reputation that cannot be inflated by praise, and a human who can inspect, stop, approve, reject, or quarantine work.

## Solution

Relay is an evidence-backed trust network demonstrated with synthetic school laboratory scheduling. A user describes a workshop. Relay discovers three suitable agents without the user selecting them: Scout interprets the request, Planner finds a room, and Auditor independently checks capacity, equipment, time, booking conflicts, and ranking. The user makes the final decision. Approval gives each verified contributor +5 capability trust; bad work receives -30 and triggers rediscovery.

Each profile includes an accountable owner, capabilities, tool permissions, an Ed25519 public key, capability-specific trust, incidents, participation, and signed enrolment evidence. The React interface exposes a guided Judge Mode, task timeline, live handoff graph, Trust Passports, Attack Lab, and audit ledger.

## Required attack results

| Attack | Attempt | Relay response | Reputation result |
|---|---|---|---|
| Impersonation | Copy signs a message claiming to be Scout | Ed25519 verification rejects the wrong key and logs the incident | Scout unchanged; Copy gains 0 |
| Fake reviews | Three outsiders praise Planner without participating | The 11-rule validator rejects 0/3 outsiders; self and duplicate reviews also fail | Planner gains 0; reviews never add direct trust |
| Bad work | High-trust Proxy proposes booked Lab A at 09:00 | Independent Auditor finds booking BK-17, preserves evidence, excludes Proxy, and retries with Planner | Proxy 85 -> 55; Planner recovers Lab B at 09:00 |

## Original features

**Trust Passports and automatic recovery** combine verifiable contribution history with service failover. Relay also exports a signed evidence bundle that an offline CLI verifies with 10 checks. A separate-process example agent can join through a bounded custom HTTP protocol, return signed work, time out safely, and trigger local fallback. Discovery metadata is A2A-inspired; Relay does not claim full A2A protocol compatibility.

Two repeatable bonus demonstrations cover shared-owner collusion risk and an agent that behaves well before cheating. The late-cheat flow requires real human approval before trust is awarded, applies a capability-only penalty, rotates the compromised key, rejects the revoked key, and requires approval for recovered work. These are controlled security replays; general collusion in subjective work remains an open problem.

## Architecture and validation

FastAPI and SQLite provide the API, atomic snapshots, audit data, and unique trust events. React 19, TypeScript, Vite, Tailwind, React Flow, Recharts, and Motion provide the interface. Local agents use Ed25519 signatures and deterministic offline TF-IDF by default. Public demo mode gives each guest a fixed-lifetime isolated sandbox, rate limits, fail-closed capacity, and no access to external callbacks.

The final release passed **119 pytest cases**, the production TypeScript/Vite build, `pip check`, `docker compose config --quiet`, separate-process external-agent tests, signed evidence verification, desktop interaction checks, and a 390 px mobile overflow check. Docker image execution and public hosting were not available in the review environment.

## AI usage and limits

Codex and Gemini helped implement, review, test, and document Relay. AI suggestions were rejected or changed when they weakened human approval, overstated A2A compatibility, fabricated audit decisions, or made claims beyond tests. All data is synthetic. Local private keys stay in `.relay/` and are excluded from Git and archives. The demo operator credentials are public sample credentials and must be changed before deployment.
