# Relay Competitive Strategy

**Review date:** 27 December 2026  
**Scope:** Public Dumroo Hackathon 2026 Problem 2 repositories and demos found through GitHub. Private and unindexed submissions cannot be assessed.

## Executive verdict

Relay already covers every required Problem 2 behavior and presents the clearest end-to-end evidence trail: signed handoffs, capability-specific trust, independent verification, automatic recovery, human approval, Trust Passports, and a six-view operator UI.

The public field has moved beyond the three required attacks. The strongest entries reduce judge effort with a hosted demo and short video, connect agents as separate processes or let an outside agent join, and test additional attacks such as collusion, stolen keys, or agents that behave well before cheating.

Relay should compete as a **verifiable trust control plane for agent teams**. The school-lab task is the proof case; the product story is portable identity, evidence, trust, recovery, and human control.

## Public competitor snapshot

| Entry | Strongest public evidence | Advantage over Relay | Relay advantage |
|---|---|---|---|
| [Invigilator](https://github.com/RanadeChaitanya/Dumroo-AI-) | Bring-your-own agent flow, eight built-in agents, capability trials, key replacement, and ten documented attacks | Real outside-agent participation and broader red-team coverage | Relay has a more focused workflow, automatic recovery graph, stronger evidence-first operator experience, and a simpler three-minute story |
| [AgentNet](https://github.com/hafiznaveedchuhan-ctrl/agentnet-trust) | [Hosted demo](https://agentnet-trust.vercel.app), [four-minute video](https://youtu.be/LPZDXO81Aug), Ed25519 owner vouching, stake, owner caps, and a multi-process HTTP demo | Lowest judge friction and demonstrated process separation | Relay has capability-specific Trust Passports, richer task artifacts, independent constraint audit, and a broader polished UI |
| [Social Network for AI Agents](https://github.com/nilakshi09/dumroo-agent-network) | [Hosted per-visitor demo](https://dumroo-agent-network.vercel.app), surprise tests, stop-and-replace flow, and an extra collusion attack | Visitors can safely try everything without setup; extra adversarial scenario | Relay has deeper audit views, explicit approval, evidence export, and deterministic auto-recovery from a concrete conflict |
| [Argus](https://github.com/nishanroy561/Argus--Dumroo-AI-hackathon) | EigenTrust, DeepEval quality gates, signed audit ledger, auto-quarantine | Recognizable reputation algorithm and model-based quality evaluation | Relay's checks are deterministic, explainable, offline, reproducible, and capability-specific |
| [Agent Trust Network](https://github.com/Tanish12-codes/agent-trust-network) | Extensive security tests and candid documentation of attacks that still get through | Strong adversarial honesty and test depth | Relay has a more complete product UI, persistent SQLite evidence, automatic recovery, and submission-ready documentation |

## What will decide the ranking

### 1. Judge effort

A judge should understand the result within three minutes and run it without installing dependencies. Two public competitors already provide hosted demos, and AgentNet also provides a short video.

**Relay target:** public read-only demo, one-click private demo reset, and a 3–4 minute video showing normal teamwork, one failed attack, bad-work recovery, and the evidence bundle.

### 2. Real interoperability

Relay can verify an external Ed25519 enrolment proof, but an enrolled external key is intentionally excluded from task discovery because no signing endpoint is connected. Invigilator accepts outside agents, and AgentNet demonstrates agents in separate processes over HTTP.

**Relay target:** connect one external agent over HTTP and publish an A2A Agent Card at `/.well-known/agent-card.json`. The outside agent must be discovered by capability, receive an assignment, return a signed handoff, and appear in the same Trust Passport and audit flow as local agents.

Official reference: [A2A Agent Discovery](https://a2a-protocol.org/latest/topics/agent-discovery/).

### 3. Adversarial depth

The required impersonation, fake review, and bad-work cases are now table stakes in the public field.

**Relay target:** add two attacks that exercise the trust model rather than create more visual cards:

1. **Collusion:** two legitimate owners praise each other or coordinate bad work. Show owner-diversity weighting, task-bound evidence, and a residual known limitation.
2. **Late cheat or stolen key:** a trusted agent behaves correctly, cheats later, and triggers probation, key rotation, or capability-specific quarantine.

### 4. Independent proof

Relay already downloads a sanitized evidence JSON file. Its next step is to make the export independently verifiable.

**Relay target:** sign a canonical manifest with a Relay network Ed25519 key and ship `scripts/verify_evidence.py`. A judge should be able to run one command and see identity signatures, artifact hashes, trust-event idempotency, and the manifest signature pass or fail.

### 5. Product positioning

Several public entries use a school quiz or marks task. Relay should avoid being remembered as another school demo.

**Relay target:** lead with **“Trust infrastructure for teams of agents.”** Keep lab scheduling as the deterministic demo, then show a second small scenario such as IT incident triage using the same identity, discovery, trust, audit, and recovery core.

## Recommended build order

| Priority | Deliverable | Why it matters | Definition of done |
|---|---|---|---|
| P0 | Hosted demo + short video | Removes the largest presentation disadvantage | **Prepared locally (Phase 6)** — signed per-visitor guest sandboxes, TTL cleanup, rate limits, healthcheck, and [DEPLOYMENT.md](DEPLOYMENT.md). Public hosting & video remain manual steps. |
| P0 | Judge Mode | Makes the strongest evidence impossible to miss | **Done (Phase 1)** — guided 9-step persisted walkthrough, human-approval gates, fresh reset, and sanitized JSON export (Phase 3 manifest signing pending) |
| P0 | Real external agent | Converts external enrolment from a profile feature into actual interoperability | **Done (Phase 2)** — `/.well-known/agent-card.json`, strict HTTP/SSRF protocol, capability trial, health check, `examples/external_agent/agent.py`, timeout fallback, and quarantine/stop |
| P1 | Signed evidence verifier | Turns UI claims into portable proof | **Done (Phase 3)** — network Ed25519 manifest signing, canonical SHA-256 payload digest, offline `scripts/verify_evidence.py` (10 checks), and tamper tests |
| P1 | Collusion + late-cheat attacks | Moves beyond the mandatory baseline | **Done (Phase 4)** — Attack 4 (collusion + owner diversity + residual limit) and Attack 5 (late cheat + capability probation + Ed25519 key rotation & revoked-key rejection) |
| P1 | Competition scorecard | Gives judges measurable outcomes | **Done (Phase 1)** — verified identities, signatures checked, attacks contained, fake trust gained, recovery metrics, human decisions, and export status |
| P2 | Second domain adapter | Proves the architecture is reusable | Same core runs an IT triage scenario with only domain data and handlers changed |

## Three-minute judge story

1. **Identity:** open Scout's Trust Passport and point to the Ed25519 fingerprint, owner approval, permissions, and capability trust.
2. **Autonomy:** launch one natural-language request and show Relay selecting Scout, Planner, and Auditor without a human choosing teammates.
3. **Evidence:** open the signed schedule handoff and independent checks for capacity, equipment, availability, and booking conflicts.
4. **Human control:** approve the normal task, then show the capability-specific trust changes.
5. **Attack:** run impersonation and show the invalid signature with no victim penalty.
6. **Recovery:** run bad work; show `BK-17`, Proxy `85 -> 55`, Planner rediscovery, and the recovered Lab B result on the live graph.
7. **Proof:** download the signed evidence bundle and verify it offline with `python3 scripts/verify_evidence.py relay-evidence-<id>.json --expected-fingerprint <fp>`.

## Claims to avoid until implemented

- Do not claim that external agents currently execute work; Relay verifies their enrolment but does not connect a signing endpoint.
- Do not claim distributed execution; current workers share one process.
- Do not call the plain JSON export tamper-proof until the signed manifest and verifier are implemented.
- Do not claim collusion resistance beyond the current rules; participant reviews add zero trust, but legitimate participants can still coordinate.

## Success bar

Relay is ready to compete for the top position when a judge can open a public URL, finish the guided proof in three minutes, watch one genuinely external agent join, see recovery from a stronger attack, and independently verify the downloaded evidence.
