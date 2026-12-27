# Final-Round Technical Interview Preparation

Short, clear answers you can explain confidently in your own words.

## 18 Core Questions & Answers

1. **Why this architecture (modular monolith + SQLite)?** It keeps every agent independently registered with its own key, capability, permissions, and handler while remaining reproducible with a single `bash run.sh` command and zero cloud setup.
2. **How do independent agents communicate?** Through the orchestrator in `backend/app/core/orchestrator.py` using signed JSON envelopes binding `task`, `step`, `attempt`, `actor`, `input` digest, unique `message` ID, and `output`.
3. **How does automatic discovery work?** `discover()` in `backend/app/core/discovery.py` filters strictly *before* ranking: verified signature, owner approval, declared capability, granted permission, online, local signing ready, not quarantined, not excluded/self-verify, and score `>= MIN_SCORE (60)`. Eligible candidates sort by `(-score, agent_id)`.
4. **How do digital signatures prove identity?** Every agent holds a local Ed25519 key pair. Registration uses a one-time challenge nonce signed by that key; every subsequent task message is verified against the registry's stored public key.
5. **How does local owner approval work?** After proof-of-possession, the operator approves the fictional owner-to-agent binding (`approved = True`). We explicitly disclose that this simulates real-world ownership verification.
6. **Why are identity and reputation different?** `Proxy` proves a **valid identity** (real key, approved owner) yet still loses trust when it submits **bad work** (`BK-17`). Identity answers *"who are you?"*; reputation answers *"should we trust you for this skill?"*.
7. **Why capability-specific trust?** An agent skilled at `interpret` or `review` shouldn't automatically qualify for `schedule`. Scores are stored per capability (`scores[skill]`).
8. **How are fake reviews rejected?** `review()` in `backend/app/scenarios/fake_reviews.py` checks signature, approval/online/permission, task exists and is `COMPLETED`, not self-review, reviewer participated in the task, artifact belongs to author, and no duplicate `(artifact, reviewer)` review (also enforced by SQLite `UNIQUE`). Reviews add `+0` points and keep the signed `body` unchanged.
9. **How is incorrect work detected?** `audit()` in `backend/app/agents/auditor_agent.py` uses its own TF-IDF index and independently enumerates all approved rooms/slots/bookings from `data/*.json`. It never calls Scout or Planner.
10. **How does automatic recovery work?** On audit rejection, Relay saves the rejected artifact, subtracts `PENALTY (30)` once, adds the author to `blocked`, increments `attempt`, and runs `discover()` again (up to `MAX_RETRIES = 1`).
11. **How does Stop handle late results?** `decide(..., "stop")` persists `STOPPED`, clears `assignment = None`, and sets `stopped_at`. If an in-flight worker finishes later, `receive()` checks status and assignment and discards the result.
12. **How are duplicate trust updates prevented?** Two layers: `state["credits"]` token check in `change()` AND a SQLite `UNIQUE(session_n, event_key)` constraint on the `trust_events` table.
13. **Where is AI genuinely used?** Offline mode uses `scikit-learn` TF-IDF cosine similarity + deterministic rule parsing (not generative AI). Optional AI-Enhanced mode (`backend/app/ai/`) connects to Ollama or an OpenAI-compatible API strictly for intent extraction under Pydantic validation.
14. **Why is deterministic verification important?** LLMs can hallucinate rooms or miss booking conflicts. Scheduling validity and security decisions must always be checked deterministically against source records.
15. **What limitations remain?** Shared-process runtime holds local keys, simulated local owner approvals, synthetic baseline scores, lexical offline retrieval, and collusion among real participants is not fully prevented.
16. **How would this scale in production?** Separate agent processes/containers with remote mTLS or KMS/HSM-held keys, external IdP/OIDC owner verification, Postgres with row-level locks, async task queues, and real calendar connectors behind strict RBAC.
17. **Which parts were AI-generated?** Documented honestly in `docs/AI-USAGE-LOG.md` (baseline Codex pass + Antigravity v2 upgrade and headless Chrome QA).
18. **Which engineering decisions matter most?** Keeping policy constants in `backend/app/core/policy.py`, refusing to penalize impersonation victims, separating `expected_results.json` from runtime agents, enforcing DB-level `UNIQUE` constraints, and building `Live Network` (React Flow) from real persisted artifacts.

---

## 3 Live Coding Change Rehearsals

### Rehearsal 1 — Change `MIN_SCORE` from `60` to `81`
- File: `backend/app/core/policy.py` (`MIN_SCORE = 81`).
- Restart server, click **Fresh demo session**, run default 30-seat robotics request.
- Expected effect: **Planner (`80`)** and **Reserve (`72`)** both fall below `81`, so discovery fails safely with `No eligible worker` (`FAILED`).
- Verify test expectation change (don't leave broken!), then restore `MIN_SCORE = 60`.

### Rehearsal 2 — Change `PENALTY` from `30` to `20`
- File: `backend/app/core/policy.py` (`PENALTY = 20`).
- Restart server, click **Fresh demo session**, run **Attack Lab -> Bad Work + Recovery**.
- Expected effect: **Proxy** drops `85 -> 65` (still **above** `60`!), yet **Planner** still wins Attempt 2 because Proxy is explicitly added to `task["blocked"]` for the current task retry!
- Restore `PENALTY = 30` afterwards.

### Rehearsal 3 — Add a new scheduling agent with starting score `83`
- File: `data/agents.json`: add `{"id": "helper", "name": "Helper", "owner": "Maker Lab", "skill": "schedule", "initial_score": 83, "handler": "planner", "description": "Extra backup scheduler."}`.
- Restart server, click **Fresh demo session**.
- Expected effect: **Helper (`83`)** now outranks **Planner (`80`)** and **Reserve (`72`)** on normal runs, while **Proxy (`85`)** still outranks Helper during the Bad-Work test!
- Remove the test seed afterwards and re-run `.venv/bin/python -m pytest -q`.
