# Build Relay • Dumroo Problem 2 • Social Network for AI Agents

Act as the lead engineer, product designer and QA owner in my current workspace. Implement the complete working project now. I need runnable code, a usable UI, real automated tests, an honest review and demo materials in the repository. Continue beyond planning. If an implementation already exists, run it, map its gaps to the checklist below, preserve working features and improve it in place. If the workspace is empty, build it from scratch. Make routine decisions autonomously. Do not publish, submit, push, contact anyone or use real accounts, real student data or payments.

## 1. Establish the contract

Read the repository instructions, current branch, working tree, README, dependency manifests and any supplied organizer PDF, Dumroo-Build-Plan.md and lab-fixtures.json. Preserve local changes and unrelated files. The official challenge text takes precedence if present. If unavailable, continue using the requirements here and label unverified assumptions. Do not spend time checking the event timer.

The product is a network in which agents register, demonstrate identity and operator ownership, advertise abilities and permissions, find partners automatically, cooperate on one real task, earn or lose trust based on evidence and stay under human control. Demonstrate three legitimate collaborators and separate test adversaries for impersonation, fake feedback and bad work. The human must see who did what and be able to halt work. Use only fictional test identities and fabricated data.

The supplied explanation assigns 25 points to discovery and teamwork, 25 to trust and attacks, 20 to code quality, 15 to original thinking and 15 to the demo, explanation and AI log. Prioritize in that order. This is a working interpretation of the supplied material. Do not promise scores. Our school scenario, stack, trust values and visual style are engineering choices.

## 2. Build a narrow, defensible demo

A teacher needs a robotics workshop for 30 students on Monday at 09:00 or 10:00. The teacher selects constraints, never a worker. Show how the network chooses agents and produces a verified recommendation. No external booking takes place. A verified but unreliable worker must be caught by its work, then replaced automatically. Reuse the same discovery and authorization code for every run.

Use Python 3.12, FastAPI, Pydantic v2, SQLite, cryptography, scikit-learn, pytest, HTTPX and a same-origin HTML/CSS/JS UI. Keep a single local server, one worker process, runtime data outside Git and zero mandatory credentials. Use an existing equivalent stack when changing it would lose working features. Prefer small readable modules and an offline startup. Avoid unrelated login flows, cloud dependencies, vector databases, blockchain, social feeds or a large rewrite.

Suggested repository map, with equivalent subdivisions allowed

```text
README.md
requirements.txt
.gitignore
run.sh
data/labs.json
relay/__init__.py
relay/app.py             # app factory, validated routes, local static UI
relay/policy.py          # seed profiles, thresholds, retry and score constants
relay/identity.py        # registration, signature verification, candidate selection
relay/agents.py          # Scout, Planner, Reserve, Auditor and isolated faulty worker
relay/workflow.py        # state machine, signed dispatch, cancellation and trust
relay/scenarios.py       # local messages and review decisions
relay/store.py           # transaction boundaries, audit and restart policy
relay/static/index.html
relay/static/style.css
relay/static/app.js
tests/expected.json
tests/test_agents.py
tests/test_network.py
tests/test_api.py
docs/DEMO.md
docs/ONE-PAGE.md
docs/AI-LOG.md
docs/REVIEW.md
```

## 3. Implement real agents and discoverable capabilities

Each worker is an independently registered actor with a distinct key, ID, test owner, handler address, capability, granted tools, online/quarantine state, skill scores and history. Local handlers are acceptable for this design. Explicitly document shared-process trust. Keep workflow logic separate from the workers. Each nonterminal worker requests the next capability in a structured signed handoff. The registry chooses the partner. Never select an agent by a fixed name, UI dropdown or precomputed answer.

- Scout interprets the activity using offline TF-IDF retrieval over a tiny activity catalogue. Ignore generic terms like “workshop”. Robotics, robots, robot kits and sensors require robot_kits. Biology, microscopy, microscope, slides and cells require microscopes. Return NEEDS_CLARIFICATION for unknown or ambiguous activities. Preserve explicit seats and allowed times. Issue a schedule request.
- Planner and Reserve independently implement the scheduling role. Search capacity, equipment, availability and allowed times. Rank by earliest time, then smallest sufficient room, then room ID. Request verify. Return structured NO_FIT if there is no room.
- Auditor reads the original request and approved snapshot. Independently check capacity, time, equipment, bookings, correct ranking and false NO_FIT. Do not call Planner to validate Planner. Produce a signed verdict, including exact failed constraints and booking IDs. The author cannot verify its own work.
- Add a separate faulty scheduler Proxy, a copycat identity and three synthetic reviewers. They never count as the legitimate team.
- Where a working local language model is already available, add an optional structured intent extractor under a short timeout. Validate outputs and show which mode ran. Default to the offline route. Describe TF-IDF accurately as lexical retrieval. Do not invent model calls or let a model authorize actions, invent room data, set scores or decide verification.

If no fixture is available, create Monday slots 09:00, 10:00 and 11:00. Labs A, B and D have robot kits with capacities 32, 30 and 24. Lab C has microscopes and capacity 40. BK-17 occupies A at 09:00. BK-18 occupies B at 10:00. Use an immutable snapshot per run. Separate expected values into tests. No worker may read test answers.

| Input | Expected result |
|---|---|
| Robotics, 30, 09 or 10 | Lab B at 09:00 |
| Robotics, 31, 09 or 10 | Lab A at 10:00 |
| Robotics, 33, 09 or 10 | NO_FIT |
| Biology slides, 36, 09 | Lab C at 09:00 |
| Robot kits, 24, 09 | Lab D at 09:00 |
| Robotics, 30, 10 or 11 | Lab A at 10:00 |
| Poetry, 30, 09 | NEEDS_CLARIFICATION |

## 4. Enforce trust in the backend

1. Use library Ed25519 signatures. Generate unique keys locally. Bind identity to a one-time server challenge over the profile. Verify possession, reject reused challenges and duplicate IDs and require explicit local operator approval of the owner and permitted tools. Provide a live registration path for an extra scheduler. Disclose the test owner model. Never accept client-supplied scores. Never expose secret keys, even in logs.
2. Filter before ranking. Require approved identity, exact skill, tool grant, availability, no quarantine, no self-verification and skill trust at least 60. Sort by descending skill score, then stable ID. Show the candidate list, reason for each rejection and winning rule. Fail clearly if no worker qualifies. Use synthetic initial scores Scout 84, Planner 80, Reserve 72, Auditor 91 and Proxy 85. Proxy participates only in its isolated scenario. Give Proxy the stable ID alt-proxy to resolve a tie at 85 by the same lexical rule. If earlier runs prevent the scenario from reproducing, offer a fresh isolated session without deleting history.
3. Sign deterministic messages binding task, actor, capability, attempt, input reference, unique message ID and output. Verify against the stored key, current assignment and tool grant before accepting. Reject invalid, stale, replayed or mismatched results. Validate the schema before routing. Store evidence for accepted and rejected work.
4. Use persisted per-skill trust. Award +5 once per contributing skill on approved work. Subtract 30 once from a verified scheduler whose proposal fails independent validation. Clamp to 0–100. Record before, after, reason and artifact. Never penalize the victim of a forged identity. Reviews are evidence-only and add zero points. Keep unique event keys and update decisions, scores and history transactionally.
5. Persist RUNNING, AWAITING_APPROVAL, COMPLETED, REJECTED, STOPPED, FAILED and NEEDS_CLARIFICATION. Check cancellation before dispatch, at result acceptance and at final commit. Drop in-flight results after Stop. Prevent stale approvals and duplicate rewards. Preserve terminal states across refresh. Mark interrupted runs safely on restart. Allow one automatic recovery attempt, exclude the failing worker and verify again. Only show an approved final result after a human decision. A rejected proposal stays visible in evidence only.

## 5. Execute three local defensive tests

Use the same app services as normal runs. Scenario controls prepare test inputs only. Never display canned success messages.

| Test | What judges must see |
|---|---|
| Impersonation | A separate local identity claims Scout. Wrong-key signature rejected by the normal verifier. No handoff, key replacement or victim score change. |
| Fake reviews | After a completed task, three signed outsiders praise a real artifact. Zero of three accepted. No score gain. Show a valid participant comment as a positive control, then reject a duplicate. Check task, participation, artifact ownership, signature and self-review. |
| Bad work | Proxy wins normal discovery, signs a Lab A 09:00 proposal and passes identity checks. Auditor reports BK-17. Proxy scheduling trust falls 85 → 55. Discovery excludes Proxy, Planner returns B at 09:00 and Auditor verifies it. Stop for human approval. |

Also prove that Stop after Scout prevents Planner, approval and reward, even after refresh. Quarantining Planner must select Reserve next time. Require a reason for a human rejection. Let operators inspect the signed evidence and restart a task with changed constraints.

## 6. API and dashboard

Implement these routes or equivalent documented contracts. Never accept arbitrary code, remote URLs, handler paths, scores or trust decisions from the browser.

| Method and path | Contract |
|---|---|
| GET /api/state | Current public profiles, catalogue, runs, artifacts, reviews and evidence |
| POST /api/agents/register | Operator-approved local enrolment with name and owner |
| POST /api/agents/{id}/quarantine | Block or restore with a boolean and audit record |
| POST /api/tasks | Start validated activity, seat count, times and optional manual stepping |
| POST /api/tasks/{id}/step | Advance one checkpoint in manual mode only |
| POST /api/tasks/{id}/decision | Approve, reject with reason, or stop |
| POST /api/scenarios/{name} | impersonation, fake-reviews, valid-review or bad-work |
| POST /api/sessions | Start a clean independent demo, preserving prior evidence |

Example request

```json
{"text":"Robotics workshop","seats":30,"allowed":["09:00","10:00"],"manual":false}
```

Design a polished responsive operations console called Relay. Dark navy header, restrained indigo accent, readable typography, clear active state and enough contrast. Put the teacher input, allowed-time chips and Start button above three regions. Left shows worker profiles and skill trust. Center shows the task, persistent Stop, current handoff, status, timestamps, final result and approval actions. Right shows the scenario controls, outcomes and trust changes. Click a discovery event to inspect candidates. Click an artifact to see its structured evidence, signature and verification. Provide empty, loading, success, error, blocked and recovery states, keyboard focus, small-screen stacking and accessible labels. Use server state, escape untrusted output and handle network errors. No fake live data, decorative controls or external assets required.

## 7. Execute, test and review

Work in vertical slices. Target hours 0–2 for data and workers, 2–4 for identity and discovery, 4–6 for end-to-end collaboration, 6–9 for attacks and controls, 9–11 for UI, 11–13 for testing, 13–14 for reproducibility and the remainder for documentation, rehearsal and submission preparation. Keep the core path runnable throughout. Cut optional polish first.

- Run real pytest tests using temporary storage. Cover all seven cases, changed inputs, false NO_FIT, competing workers, no eligible worker, permission removal, one-use proof, duplicate ID, tampering, replay, all three scenarios, one retry, honest review, outsider, duplicate and self-review, quarantine, rejection, double approval, Stop during work and restart. Include an API integration test and verify score changes are scoped.
- Start the real server on loopback. Exercise the primary flow in a browser at desktop and mobile widths. Check console errors, overflow, buttons, live updates, refresh, rejection, recovery and stopping. Fix defects and rerun. If a tool is unavailable, say exactly what remains untested.
- Review the diff for hard-coded winners, cross-task evidence reuse, approval races, secret leakage, stale UI, test leakage and misleading claims. Test from a fresh directory. Include exact macOS setup, run and reset commands. Keep the version a judge can run with no API keys.
- Produce README, a three-minute demo script, one-page design and attack report, honest AI usage log and a requirements-to-test matrix. Record actual measured results, AI suggestions, errors, changes and rejections. Never fabricate evidence. Include limitations, excluded features and one small live-change rehearsal using the threshold in policy.py.
- Prepare a source ZIP without virtual environments, private keys, runtime databases, credentials, personal data, caches or Git history. Do not upload externally. Finish with actual files created, commands executed, test totals, observed results, known gaps, and exact steps for the human demo. Do not claim a recording or submission exists unless completed.

Start by inspecting the workspace and then implement the full solution. Stop only when verified or blocked by a concrete dependency.
