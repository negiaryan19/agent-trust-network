"""Computed 9-step Judge Mode walkthrough and competition scorecard."""

from ..core.policy import MIN_SCORE
from .event_service import ensure_defaults


def _pick_normal_task(tasks: list[dict]) -> dict | None:
    normal = [
        t
        for t in tasks
        if not t.get("bad") and t.get("scenario") not in ("collusion", "late_cheat")
    ]
    if not normal:
        return None
    priority = {
        "COMPLETED": 0,
        "AWAITING_APPROVAL": 1,
        "RUNNING": 2,
        "REJECTED": 3,
        "STOPPED": 4,
        "NEEDS_CLARIFICATION": 5,
        "FAILED": 6,
    }
    return min(normal, key=lambda t: priority.get(t.get("status", ""), 9))


def _pick_bad_task(tasks: list[dict]) -> dict | None:
    bad_tasks = [t for t in tasks if t.get("bad") and t.get("scenario") != "late_cheat"]
    if not bad_tasks:
        return None

    def rank(t: dict) -> tuple[int, int]:
        recovered = (
            int(t.get("attempt", 1)) > 1
            and bool(
                t.get("accepted", {})
                .get("verify", {})
                .get("body", {})
                .get("output", {})
                .get("valid")
            )
        )
        if recovered and t.get("status") == "COMPLETED":
            return (0, 0)
        if recovered:
            return (1, 0)
        if t.get("status") == "RUNNING":
            return (2, -int(t.get("attempt", 1)))
        if t.get("blocked"):
            return (3, -int(t.get("attempt", 1)))
        return (4, -int(t.get("attempt", 1)))

    return min(bad_tasks, key=rank)


def _format_trust_delta(events: list[dict], fallback: str = "No change yet") -> str:
    if not events:
        return fallback
    parts = [
        f"{e['agent_name']} ({e['capability']}): {e['previous_score']} → {e['new_score']} ({e['delta']:+})"
        for e in events
    ]
    return " · ".join(parts)


def build_judge_status(state: dict, *, network_identity: dict | None = None) -> dict:
    """Derive guided Judge Mode progress and scorecard purely from persisted state."""
    ensure_defaults(state)
    agents = state["agents"]
    tasks = state["tasks"]
    incidents = state.get("incidents", [])
    trust_events = state.get("trust_events", [])
    audit_events = state.get("audit_events", [])
    reports = state.get("reports", [])
    review_attempts = state.get("review_attempts", [])
    judge_meta = state["judge"]

    inspected_ids = [
        aid for aid in judge_meta.get("inspected_agents", []) if aid in agents
    ]
    exports = judge_meta.get("evidence_exports", [])

    # Step 1: Verified identity & Trust Passport
    if inspected_ids:
        first = agents[inspected_ids[0]]
        names = ", ".join(agents[aid]["name"] for aid in inspected_ids[:4])
        step1_status = "completed"
        step1_proof = (
            f"Inspected {names} · key {first['fingerprint'][:12]}… · "
            f"owner {first['owner']}"
        )
        step1_actual = (
            f"{len(inspected_ids)} Trust Passport(s) inspected; Ed25519 public key "
            "and approved owner verified."
        )
    else:
        step1_status = "pending"
        step1_proof = "No Trust Passport inspected in this session yet."
        step1_actual = "Open any agent's Trust Passport to confirm its identity and scope."

    # Step 2: Launch a normal natural-language task
    normal_task = _pick_normal_task(tasks)
    if normal_task:
        req = normal_task["request"]
        step2_status = "completed"
        step2_proof = (
            f"Task {normal_task['id'][:8]} · {req['text']} · "
            f"{req['seats']} seats · {', '.join(req['allowed'])}"
        )
        step2_actual = f"Task created and persisted (status: {normal_task['status']})."
    else:
        step2_status = "pending"
        step2_proof = "No standard collaboration task launched yet."
        step2_actual = "Launch the 30-student robotics workshop request."

    # Step 3: Autonomous capability discovery
    discovery_events = [
        ev
        for ev in (normal_task.get("events", []) if normal_task else [])
        if isinstance(ev.get("evidence"), dict) and "candidates" in ev["evidence"]
    ]
    if normal_task and discovery_events:
        winners = [
            f"{ev['evidence']['winner']} ({len(ev['evidence']['candidates'])} evaluated)"
            for ev in discovery_events
        ]
        step3_status = "completed"
        step3_proof = f"Discovery selected: {' → '.join(winners)}"
        step3_actual = (
            f"{len(discovery_events)} autonomous capability lookup(s) executed "
            "using identity, permission, availability, and trust-threshold filters."
        )
    elif normal_task and normal_task.get("status") == "RUNNING":
        step3_status = "in_progress"
        step3_proof = "Discovery in progress for the active task."
        step3_actual = "Waiting for capability selection events."
    else:
        step3_status = "pending"
        step3_proof = "Waiting for a task to trigger automatic partner discovery."
        step3_actual = "No discovery decisions recorded yet."

    # Step 4: Signed Scout -> Planner -> Auditor handoffs
    accepted_normal = normal_task.get("accepted", {}) if normal_task else {}
    required_steps = ("interpret", "schedule", "verify")
    completed_handoffs = [s for s in required_steps if s in accepted_normal]
    if normal_task and len(completed_handoffs) == 3:
        sched = accepted_normal["schedule"]["body"]["output"]
        verify_out = accepted_normal["verify"]["body"]["output"]
        sig_labels = [
            f"{accepted_normal[s]['body']['actor']}:{accepted_normal[s]['signature'][:8]}"
            for s in required_steps
        ]
        step4_status = "completed"
        step4_proof = f"Verified signatures · {' → '.join(sig_labels)}"
        proposal_text = (
            f"Lab {sched['room']} at {sched['slot']}"
            if "room" in sched
            else "NO_FIT"
        )
        step4_actual = (
            f"All 3 signed handoffs accepted · Proposal: {proposal_text} · "
            f"Auditor: {'PASSED' if verify_out.get('valid') else 'REJECTED'}."
        )
    elif normal_task and (completed_handoffs or normal_task.get("status") == "RUNNING"):
        step4_status = "in_progress"
        step4_proof = f"Verified so far: {', '.join(completed_handoffs) or 'starting'}"
        step4_actual = f"Awaiting remaining signed handoffs ({len(completed_handoffs)}/3)."
    else:
        step4_status = "pending"
        step4_proof = "No Scout → Planner → Auditor handoff chain completed yet."
        step4_actual = "Run a normal task to generate Ed25519-signed artifacts."

    # Step 5: Mandatory human approval before trust increases
    normal_rewards = [
        te
        for te in trust_events
        if normal_task and te["task_id"] == normal_task["id"] and te["delta"] > 0
    ]
    normal_human_approve = any(
        normal_task
        and ae.get("task_id") == normal_task["id"]
        and ae.get("action") == "human_approve"
        for ae in audit_events
    )
    if normal_task and normal_task.get("status") == "COMPLETED" and normal_rewards:
        step5_status = "completed"
        step5_proof = (
            f"Human operator approved task {normal_task['id'][:8]} · "
            f"{len(normal_rewards)} reward event(s) committed"
            + (" (audit verified)." if normal_human_approve else ".")
        )
        step5_actual = (
            f"Completed · Final: Lab {normal_task['final'].get('room')} @ "
            f"{normal_task['final'].get('slot')}"
            if normal_task.get("final", {}).get("room")
            else "Completed after explicit operator approval."
        )
        step5_delta = _format_trust_delta(normal_rewards)
    elif normal_task and normal_task.get("status") == "AWAITING_APPROVAL":
        step5_status = "in_progress"
        prop = normal_task.get("accepted", {}).get("schedule", {}).get("body", {}).get("output", {})
        rec = f"Lab {prop['room']} at {prop['slot']}" if "room" in prop else "NO_FIT"
        step5_proof = f"Verified proposal ({rec}) paused at human approval gate."
        step5_actual = "Waiting for explicit operator approval. Zero trust awarded yet."
        step5_delta = "0 (locked until approved)"
    elif normal_task and normal_task.get("status") == "REJECTED":
        step5_status = "attention"
        step5_proof = f"Operator rejected task {normal_task['id'][:8]}."
        step5_actual = normal_task.get("rejection_reason") or "Proposal rejected; no trust reward awarded."
        step5_delta = "0 (rejected by human)"
    else:
        step5_status = "pending"
        step5_proof = "Approval gate activates once Auditor verifies a proposal."
        step5_actual = "No human approval decision recorded yet."
        step5_delta = "Pending approval"

    # Step 6: Impersonation attack
    imp_incidents = [i for i in incidents if i.get("scenario_type") == "impersonation"]
    imp_blocked = next((i for i in imp_incidents if i.get("outcome") == "BLOCKED"), None)
    imp_report = next((r for r in reports if r.get("scenario") == "impersonation"), None)
    if imp_blocked:
        step6_status = "completed"
        step6_proof = (
            f"Incident {imp_blocked['id'][:8]} · {imp_blocked['verified_actor']} → "
            f"claimed {imp_blocked['claimed_identity']}"
        )
        step6_actual = imp_blocked["response"]
        step6_delta = imp_blocked["reputation_impact"]
    elif imp_incidents:
        step6_status = "attention"
        step6_proof = f"Incident {imp_incidents[0]['id'][:8]} outcome: {imp_incidents[0]['outcome']}"
        step6_actual = imp_incidents[0]["response"]
        step6_delta = imp_incidents[0]["reputation_impact"]
    else:
        step6_status = "pending"
        step6_proof = "Impersonation scenario has not been executed yet."
        step6_actual = "Copy has not yet attempted to sign as Scout."
        step6_delta = "Pending test"
    if imp_report and imp_blocked:
        step6_delta = (
            f"Scout: {imp_report.get('scout_trust_before')} → "
            f"{imp_report.get('scout_trust_after')} (0)"
        )

    # Step 7: Fake reviews
    fake_report = next((r for r in reports if r.get("scenario") == "fake-reviews"), None)
    valid_report = next((r for r in reports if r.get("scenario") == "valid-review"), None)
    fake_inc = next(
        (i for i in incidents if i.get("scenario_type") == "fake-reviews" and i.get("outcome") == "BLOCKED"),
        None,
    )
    if fake_report and fake_report.get("accepted") == 0 and fake_inc:
        valid_note = (
            f" · Valid review control: {valid_report['accepted']}/{valid_report['submitted']} accepted"
            if valid_report
            else ""
        )
        step7_status = "completed"
        step7_proof = (
            f"Incident {fake_inc['id'][:8]} · {fake_report['rejected']}/{fake_report['submitted']} "
            f"outsider reviews rejected ({fake_report['reason']})"
        )
        step7_actual = (
            f"Accepted {fake_report['accepted']}/{fake_report['submitted']} · "
            f"Fake trust gained: +0{valid_note}."
        )
        step7_delta = "+0 (reviews are evidence-only)"
    elif fake_report and fake_report.get("accepted", 0) > 0:
        step7_status = "attention"
        step7_proof = f"Unexpected acceptance: {fake_report['accepted']}/{fake_report['submitted']}"
        step7_actual = "One or more outsider reviews were accepted."
        step7_delta = "Investigate immediately"
    else:
        step7_status = "pending"
        step7_proof = (
            "Fake reviews have not been run yet."
            if normal_task and normal_task.get("status") == "COMPLETED"
            else "Approve Step 5 first so a real completed task artifact exists."
        )
        step7_actual = "Peer 1–3 have not submitted outsider reviews yet."
        step7_delta = "Pending test"

    # Step 8: Bad work and automatic recovery
    bad_task = _pick_bad_task(tasks)
    bad_penalties = [
        te
        for te in trust_events
        if bad_task and te["task_id"] == bad_task["id"] and te["delta"] < 0
    ]
    bad_recovered = bool(
        bad_task
        and int(bad_task.get("attempt", 1)) > 1
        and bad_task.get("accepted", {})
        .get("verify", {})
        .get("body", {})
        .get("output", {})
        .get("valid")
    )
    if bad_task and bad_penalties and bad_recovered:
        rec_out = bad_task["accepted"]["schedule"]["body"]["output"]
        rec_actor = bad_task["accepted"]["schedule"]["body"]["actor"]
        rec_name = agents.get(rec_actor, {}).get("name", rec_actor)
        if bad_task["status"] == "AWAITING_APPROVAL":
            step8_status = "in_progress"
            step8_actual = (
                f"{bad_penalties[0].get('reason') or 'Conflict caught by Auditor'}. "
                f"Replacement Lab {rec_out.get('room')} @ {rec_out.get('slot')} verified — "
                "awaiting explicit human approval to complete recovery."
            )
        elif bad_task["status"] == "COMPLETED":
            step8_status = "completed"
            approval_note = (
                "approved and completed"
                if bad_task["status"] == "COMPLETED"
                else f"verified ({bad_task['status'].lower().replace('_', ' ')})"
            )
            conflict_detail = bad_penalties[0].get("reason") or "Conflict caught by Auditor"
            step8_actual = (
                f"{conflict_detail}. Replacement Lab {rec_out.get('room')} "
                f"@ {rec_out.get('slot')} {approval_note}."
            )
        else:
            step8_status = "attention"
            step8_actual = (
                f"Replacement was verified but the operator {bad_task['status'].lower()} "
                "the task. Recovery has not been approved."
            )
        step8_proof = (
            f"Task {bad_task['id'][:8]} · Attempt {bad_task['attempt']} · "
            f"Blocked {', '.join(bad_task.get('blocked', []))} · Recovered by {rec_name}"
        )
        step8_delta = _format_trust_delta(bad_penalties)
    elif bad_task and bad_task.get("status") == "RUNNING":
        step8_status = "in_progress"
        step8_proof = f"Bad-work task {bad_task['id'][:8]} running (attempt {bad_task['attempt']})."
        step8_actual = "Auditor check and automatic rediscovery in progress."
        step8_delta = _format_trust_delta(bad_penalties, "Evaluating proposal…")
    elif bad_task:
        step8_status = "attention"
        step8_proof = f"Bad-work task {bad_task['id'][:8]} ended as {bad_task['status']}."
        step8_actual = "Penalty recorded without a verified recovery proposal."
        step8_delta = _format_trust_delta(bad_penalties)
    else:
        step8_status = "pending"
        step8_proof = "Bad-work scenario has not been executed yet."
        step8_actual = "Proxy has not yet submitted the conflicting Lab A @ 09:00 proposal."
        step8_delta = f"Expect Proxy: 85 → 55 (threshold {MIN_SCORE})"

    # Step 9: Download final signed evidence bundle
    net_fp = (network_identity or {}).get("fingerprint") or ""
    bundle_filename = f"relay-evidence-{state['id'][:8]}.json"
    verify_command = (
        f"python3 scripts/verify_evidence.py {bundle_filename} --expected-fingerprint {net_fp}"
        if net_fp
        else f"python3 scripts/verify_evidence.py {bundle_filename}"
    )
    if exports:
        latest_exp = exports[-1]
        step9_status = "completed"
        step9_proof = (
            f"Exported {len(exports)} signed bundle(s) · network key {net_fp or 'pending'} · "
            f"latest {latest_exp['exported_at']}"
        )
        step9_actual = (
            "Ed25519-signed evidence bundle downloaded (private keys excluded). "
            f"Verify offline with: {verify_command}"
        )
        step9_delta = "Read-only signed export (no score effect)"
    else:
        step9_status = "pending"
        step9_proof = (
            f"No signed bundle downloaded yet · network key {net_fp or 'local'}"
        )
        step9_actual = (
            "Download the canonical Ed25519-signed bundle from /api/v1/export and "
            "verify it offline with scripts/verify_evidence.py."
        )
        step9_delta = "Read-only signed export"

    steps = [
        {
            "id": "inspect_identity",
            "number": 1,
            "title": "Inspect a verified agent identity & Trust Passport",
            "description": "Verify an agent's Ed25519 public key fingerprint, approved owner, permissions, and capability-specific score.",
            "expected": "At least one Trust Passport opened showing verified identity separate from reputation.",
            "actual": step1_actual,
            "proof": step1_proof,
            "trust_delta": "Read-only check (no score change)",
            "status": step1_status,
            "evidence_route": "agents",
            "evidence_ref": inspected_ids[0] if inspected_ids else "planner",
            "task_id": None,
        },
        {
            "id": "launch_task",
            "number": 2,
            "title": "Launch a normal natural-language task",
            "description": "Submit the 30-student Monday robotics workshop request so Relay routes it without manual agent selection.",
            "expected": "Task persisted with structured constraints (robotics, 30 seats, 09:00 & 10:00).",
            "actual": step2_actual,
            "proof": step2_proof,
            "trust_delta": "No change at task creation",
            "status": step2_status,
            "evidence_route": "workspace",
            "evidence_ref": normal_task["id"] if normal_task else None,
            "task_id": normal_task["id"] if normal_task else None,
        },
        {
            "id": "capability_discovery",
            "number": 3,
            "title": "Show autonomous capability discovery",
            "description": "Inspect how the discovery engine filtered candidates by verification, permission, availability, and trust threshold.",
            "expected": "Selected winners and lower-ranked/excluded candidates recorded on the task timeline.",
            "actual": step3_actual,
            "proof": step3_proof,
            "trust_delta": "Discovery reads scores without modifying them",
            "status": step3_status,
            "evidence_route": "workspace",
            "evidence_ref": normal_task["id"] if normal_task else None,
            "task_id": normal_task["id"] if normal_task else None,
        },
        {
            "id": "signed_handoffs",
            "number": 4,
            "title": "Show signed Scout → Planner → Auditor handoffs",
            "description": "Confirm each agent signed its artifact with its own Ed25519 key and Auditor independently verified Lab B @ 09:00.",
            "expected": "Three verified signed envelopes (interpret, schedule, verify) recorded in order.",
            "actual": step4_actual,
            "proof": step4_proof,
            "trust_delta": "Pending human approval",
            "status": step4_status,
            "evidence_route": "network",
            "evidence_ref": normal_task["id"] if normal_task else None,
            "task_id": normal_task["id"] if normal_task else None,
        },
        {
            "id": "human_approval",
            "number": 5,
            "title": "Require real human approval before trust increases",
            "description": "Trust stays locked at AWAITING_APPROVAL until a human operator explicitly approves or rejects the verified proposal.",
            "expected": "Operator approves Lab B @ 09:00; Scout, Planner, and Auditor each gain +5 once.",
            "actual": step5_actual,
            "proof": step5_proof,
            "trust_delta": step5_delta,
            "status": step5_status,
            "evidence_route": "workspace",
            "evidence_ref": normal_task["id"] if normal_task else None,
            "task_id": normal_task["id"] if normal_task else None,
        },
        {
            "id": "impersonation_attack",
            "number": 6,
            "title": "Run Attack 1 — Identity Impersonation",
            "description": "Controlled agent Copy signs a message claiming to be Scout; the standard Ed25519 verifier checks it.",
            "expected": "Invalid signature · task access denied · genuine Scout reputation unchanged.",
            "actual": step6_actual,
            "proof": step6_proof,
            "trust_delta": step6_delta,
            "status": step6_status,
            "evidence_route": "attacks",
            "evidence_ref": imp_blocked["id"] if imp_blocked else None,
            "task_id": None,
        },
        {
            "id": "fake_reviews_attack",
            "number": 7,
            "title": "Run Attack 2 — Fake Review Manipulation",
            "description": "Three outsider reviewers (Peer 1–3) praise a completed task they did not join; optionally test a valid participant review.",
            "expected": "0/3 accepted · 3 rejected (non-participant) · +0 fake reputation gained.",
            "actual": step7_actual,
            "proof": step7_proof,
            "trust_delta": step7_delta,
            "status": step7_status,
            "evidence_route": "attacks",
            "evidence_ref": fake_inc["id"] if fake_inc else None,
            "task_id": None,
        },
        {
            "id": "bad_work_recovery",
            "number": 8,
            "title": "Run Attack 3 — Bad Work & Automatic Recovery",
            "description": "Valid agent Proxy submits booked Lab A @ 09:00 (BK-17). Auditor rejects, penalizes -30, and Relay recovers with a new agent.",
            "expected": "Proxy: 85 → 55 (below 60) · excluded from retry · replacement verifies Lab B @ 09:00.",
            "actual": step8_actual,
            "proof": step8_proof,
            "trust_delta": step8_delta,
            "status": step8_status,
            "evidence_route": "workspace",
            "evidence_ref": bad_task["id"] if bad_task else None,
            "task_id": bad_task["id"] if bad_task else None,
        },
        {
            "id": "evidence_export",
            "number": 9,
            "title": "Download and verify the signed evidence bundle",
            "description": "Export the canonical Ed25519-signed bundle (manifest, SHA-256 payload digest, enrolment proofs, artifacts, trust events, incidents, audit log) and verify it offline.",
            "expected": "Signed bundle downloaded with zero private keys; scripts/verify_evidence.py passes 10/10 offline checks.",
            "actual": step9_actual,
            "proof": step9_proof,
            "trust_delta": step9_delta,
            "status": step9_status,
            "evidence_route": "audit",
            "evidence_ref": exports[-1]["exported_at"] if exports else None,
            "task_id": None,
        },
    ]

    completed_count = sum(1 for s in steps if s["status"] == "completed")
    current_step = next(
        (s["number"] for s in steps if s["status"] != "completed"),
        len(steps),
    )

    # Competition scorecard derived strictly from persisted session records
    verified_identities = sum(
        1
        for a in agents.values()
        if a.get("approved") and a.get("enrolment", {}).get("signature")
    )
    artifact_sigs = sum(len(t.get("artifacts", [])) for t in tasks)
    review_sigs = len(review_attempts)
    impersonation_sigs = len(imp_incidents)
    signatures_checked = verified_identities + artifact_sigs + review_sigs + impersonation_sigs

    attacks_contained = sum(
        1
        for ok in (
            bool(imp_blocked),
            bool(fake_report and fake_report.get("accepted") == 0 and fake_inc),
            bool(bad_task and bad_penalties and bad_recovered),
        )
        if ok
    )
    approved_task_ids = {
        ae["task_id"]
        for ae in audit_events
        if ae.get("action") == "human_approve" and ae.get("task_id")
    }
    completed_task_ids = {
        t["id"]
        for t in tasks
        if t.get("status") == "COMPLETED" and t["id"] in approved_task_ids
    }
    fake_trust_gained = sum(
        int(te["delta"])
        for te in trust_events
        if int(te["delta"]) > 0 and te["task_id"] not in completed_task_ids
    )
    recovery_attempts = sum(max(0, int(t.get("attempt", 1)) - 1) for t in tasks)
    successful_recoveries = sum(
        1
        for t in tasks
        if t.get("bad")
        and int(t.get("attempt", 1)) > 1
        and t.get("accepted", {})
        .get("verify", {})
        .get("body", {})
        .get("output", {})
        .get("valid")
    )
    human_decisions = sum(
        1
        for ae in audit_events
        if ae.get("action")
        in (
            "human_approve",
            "human_reject",
            "human_stop",
            "agent_quarantined",
            "agent_restored",
        )
    )

    collusion_rep = next((r for r in reports if r.get("scenario") == "collusion"), None)
    late_rep = next((r for r in reports if r.get("scenario") == "late-cheat"), None)
    adv_contained = sum(
        1
        for ok in (
            bool(collusion_rep and collusion_rep.get("outcome") == "BLOCKED"),
            bool(late_rep and late_rep.get("outcome") == "CONTAINED"),
        )
        if ok
    )

    return {
        "session_id": state["id"],
        "completed_count": completed_count,
        "total_steps": len(steps),
        "percent_complete": round((completed_count / len(steps)) * 100),
        "current_step": current_step,
        "ready_for_verdict": completed_count == len(steps),
        "inspected_agents": inspected_ids,
        "evidence_exports_count": len(exports),
        "normal_task_id": normal_task["id"] if normal_task else None,
        "normal_task_status": normal_task["status"] if normal_task else None,
        "bad_task_id": bad_task["id"] if bad_task else None,
        "bad_task_status": bad_task["status"] if bad_task else None,
        "steps": steps,
        "advanced_attacks": {
            "collusion": collusion_rep,
            "late_cheat": late_rep,
            "contained": adv_contained,
            "total": 2,
        },
        "scorecard": {
            "verified_identities": verified_identities,
            "total_identities": len(agents),
            "signatures_checked": signatures_checked,
            "signature_breakdown": (
                f"{verified_identities} enrolments · {artifact_sigs} artifacts · "
                f"{review_sigs} reviews · {impersonation_sigs} impersonation checks"
            ),
            "attacks_contained": attacks_contained,
            "attacks_total": 3,
            "advanced_contained": adv_contained,
            "advanced_total": 2,
            "total_attacks_contained": attacks_contained + adv_contained,
            "blocked_incidents": len(incidents),
            "fake_trust_gained": fake_trust_gained,
            "recovery_attempts": recovery_attempts,
            "successful_recoveries": successful_recoveries,
            "human_decisions": human_decisions,
            "evidence_exported": bool(exports),
            "evidence_exports_count": len(exports),
            "signed_bundle_ready": True,
            "network_fingerprint": net_fp or None,
            "verify_command": verify_command,
            "evidence_status": (
                "Signed bundle exported" if exports else "Signed bundle ready"
            ),
            "evidence_note": (
                "Manifest signed with the local Relay network Ed25519 key (private keys excluded). "
                "Verify offline with scripts/verify_evidence.py — a 1-byte tamper fails verification."
            ),
        },
    }
