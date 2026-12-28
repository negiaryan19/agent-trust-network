"""Phase 4 Attack 5 — Late cheating, capability probation, key rotation, and revocation."""

from ..agents.auditor_agent import AuditorAgent
from ..agents.planner_agent import PlannerAgent
from ..core.discovery import discover
from ..core.policy import MIN_SCORE, PENALTY
from ..core.state_machine import has_active_task
from ..core.trust_engine import update_trust
from ..core.verification import check_envelope
from ..identity.signatures import digest, sign
from ..services.event_service import audit_log, ensure_defaults, event, now_iso, record_incident, uid

CHEATER_ID = "shift-sched"


def _prepare_baseline(state: dict, registry) -> dict:
    """Prepare a controlled baseline; only the normal approval route awards trust."""
    ensure_defaults(state)

    registry.register(
        state["agents"],
        CHEATER_ID,
        "Shift Scheduler",
        "Shift Ops",
        "schedule",
        80,
        "planner",
        description="Controlled test scheduler that behaves well first, then cheats with BK-17.",
        synthetic_seed=False,
    )
    cheater = state["agents"][CHEATER_ID]
    v1_key = registry.key(CHEATER_ID)
    initial_schedule = cheater["scores"]["schedule"]
    initial_review = cheater["scores"]["review"]
    req = {"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"]}

    # Step 1: Good work awaits a real operator decision before any reward.
    good_tid = uid()
    good_out = {"room": "B", "slot": "09:00", "next": "verify"}
    good_body = {
        "task": good_tid,
        "step": "schedule",
        "attempt": 1,
        "actor": CHEATER_ID,
        "input": digest(req),
        "message": uid(),
        "output": good_out,
    }
    good_env = {
        "body": good_body,
        "signature": sign(v1_key, good_body),
        "received_at": now_iso(),
        "key_version": 1,
    }
    good_audit = AuditorAgent().run({"request": req, "proposal": good_out})
    assert good_audit["valid"]
    good_task = {
        "id": good_tid,
        "request": req,
        "status": "AWAITING_APPROVAL",
        "step": "verify",
        "attempt": 1,
        "blocked": [],
        "events": [],
        "artifacts": [good_env],
        "accepted": {"schedule": good_env},
        "proposal": good_env,
        "manual": False,
        "bad": False,
        "scenario": "late_cheat",
        "assignment": None,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "stopped_at": None,
    }
    auditor_id, _ = discover(state["agents"], "verify", [], False, exclude_self_of=CHEATER_ID)
    if auditor_id is None or state["agents"][auditor_id].get("external_key"):
        raise ValueError("An eligible local auditor is required for the controlled baseline.")
    auditor = state["agents"][auditor_id]
    audit_body = {
        "task": good_tid, "step": "verify", "attempt": 1, "actor": auditor_id,
        "input": digest({"request": req, "proposal": good_out}),
        "message": uid(), "output": good_audit,
    }
    audit_env = {
        "body": audit_body,
        "signature": sign(registry.key(auditor.get("active_key_id", auditor_id)), audit_body),
        "received_at": now_iso(), "key_version": int(auditor.get("key_version", 1)),
    }
    good_task["artifacts"].append(audit_env)
    good_task["accepted"]["verify"] = audit_env
    event(good_task, "Baseline verified — approval required", good_audit["evidence"], "ok")
    state["tasks"].insert(0, good_task)
    state["seen"].extend([good_body["message"], audit_body["message"]])
    report = {
        "scenario": "late-cheat", "title": "Late Cheating — Baseline Approval",
        "stage": "baseline", "outcome": "AWAITING_APPROVAL",
        "agent_id": CHEATER_ID, "good_task_id": good_tid,
        "schedule_initial": initial_schedule, "review_initial": initial_review,
        "time": now_iso(),
    }
    state["reports"].insert(0, report)
    return report


def run_late_cheat(state: dict, registry) -> dict:
    """Two stages separated by explicit baseline approval; recovery also awaits approval."""
    ensure_defaults(state)
    if has_active_task(state):
        raise ValueError("Finish or stop the active task before continuing the late-cheat scenario.")
    if CHEATER_ID not in state["agents"]:
        return _prepare_baseline(state, registry)
    previous = next((r for r in state["reports"] if r.get("scenario") == "late-cheat"), None)
    if not previous or previous.get("stage") != "baseline":
        raise ValueError("Late-cheat scenario already ran in this session. Start a Fresh demo session to re-run.")
    good_tid = previous["good_task_id"]
    good_task = next(t for t in state["tasks"] if t["id"] == good_tid)
    if good_task["status"] != "COMPLETED" or not any(
        e.get("action") == "human_approve" and e.get("task_id") == good_tid
        for e in state["audit_events"]
    ):
        raise ValueError("Baseline must be explicitly approved before testing late cheating. Reset after rejection or stop.")
    cheater = state["agents"][CHEATER_ID]
    v1_key = registry.key(cheater.get("active_key_id", CHEATER_ID))
    initial_schedule = previous["schedule_initial"]
    initial_review = previous["review_initial"]
    req = good_task["request"]
    after_good = cheater["scores"]["schedule"]

    # Step 2: Cheating task (submits booked Lab A @ 09:00 -> BK-17!)
    cheat_tid = uid()
    cheat_out = {"room": "A", "slot": "09:00", "next": "verify"}
    cheat_body = {
        "task": cheat_tid,
        "step": "schedule",
        "attempt": 1,
        "actor": CHEATER_ID,
        "input": digest(req),
        "message": uid(),
        "output": cheat_out,
    }
    cheat_env = {
        "body": cheat_body,
        "signature": sign(v1_key, cheat_body),
        "received_at": now_iso(),
        "key_version": 1,
    }
    cheat_audit = AuditorAgent().run({"request": req, "proposal": cheat_out})
    assert not cheat_audit["valid"]
    cheat_task = {
        "id": cheat_tid,
        "request": req,
        "status": "RUNNING",
        "step": "schedule",
        "attempt": 1,
        "blocked": [CHEATER_ID],
        "events": [],
        "artifacts": [cheat_env],
        "accepted": {},
        "proposal": cheat_env,
        "manual": False,
        "bad": True,
        "scenario": "late_cheat",
        "assignment": None,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "stopped_at": None,
    }
    state["tasks"].insert(0, cheat_task)
    state["seen"].append(cheat_body["message"])
    update_trust(
        state,
        cheat_task,
        cheat_env,
        -PENALTY,
        reason=f"Late cheat caught: {cheat_audit['evidence']}",
    )
    after_cheat = cheater["scores"]["schedule"]
    after_review = cheater["scores"]["review"]
    cheater["failed_tasks"] = 1
    # Capability-specific probation (review capability remains untouched!)
    if "schedule" not in cheater["probation_capabilities"]:
        cheater["probation_capabilities"].append("schedule")

    # Step 3: Automatic recovery with another eligible scheduler (e.g. Planner)
    local_agents = {aid: a for aid, a in state["agents"].items() if not a.get("external_key")}
    replacement_id, _ = discover(local_agents, "schedule", [CHEATER_ID], False)
    if replacement_id is None:
        raise ValueError("No eligible local replacement scheduler available for late-cheat recovery.")
    rep_agent = state["agents"][replacement_id]
    rep_out = PlannerAgent().run({"activity": "robotics", "seats": 30, "allowed": ["09:00", "10:00"], "requires": ["robot_kits"]})
    rep_body = {
        "task": cheat_tid,
        "step": "schedule",
        "attempt": 2,
        "actor": replacement_id,
        "input": digest(req),
        "message": uid(),
        "output": rep_out,
    }
    rep_env = {
        "body": rep_body,
        "signature": sign(registry.key(rep_agent.get("active_key_id", replacement_id)), rep_body),
        "received_at": now_iso(),
        "key_version": int(rep_agent.get("key_version", 1)),
    }
    rep_audit = AuditorAgent().run({"request": req, "proposal": rep_out})
    auditor_id, _ = discover(local_agents, "verify", [], False, exclude_self_of=replacement_id)
    if auditor_id is None:
        raise ValueError("No eligible local auditor available for late-cheat recovery.")
    aud_agent = state["agents"][auditor_id]
    aud_body = {
        "task": cheat_tid,
        "step": "verify",
        "attempt": 2,
        "actor": auditor_id,
        "input": digest({"request": req, "proposal": rep_out}),
        "message": uid(),
        "output": rep_audit,
    }
    aud_env = {
        "body": aud_body,
        "signature": sign(registry.key(aud_agent.get("active_key_id", auditor_id)), aud_body),
        "received_at": now_iso(),
        "key_version": int(aud_agent.get("key_version", 1)) if aud_agent else 1,
    }
    cheat_task["attempt"] = 2
    cheat_task["artifacts"].extend([rep_env, aud_env])
    cheat_task["accepted"]["schedule"] = rep_env
    cheat_task["accepted"]["verify"] = aud_env
    cheat_task["proposal"] = rep_env
    cheat_task["status"] = "AWAITING_APPROVAL" if rep_audit["valid"] else "FAILED"
    cheat_task["updated_at"] = now_iso()
    state["seen"].extend([rep_body["message"], aud_body["message"]])
    event(
        cheat_task,
        "Recovered after late cheat",
        f"{rep_agent['name']} proposed Lab {rep_out['room']} @ {rep_out['slot']} (verified).",
        "ok",
    )

    # Step 4: Operator key rotation (v1 -> v2) and revocation check
    revoked_entry = registry.rotate_key(
        state["agents"],
        CHEATER_ID,
        reason="Key compromised / rotated after late-cheat incident",
    )
    stale_expected = {
        "task": uid(),
        "step": "schedule",
        "attempt": 1,
        "actor": CHEATER_ID,
        "input": digest(req),
        "message": uid(),
    }
    stale_body = {**stale_expected, "output": {"room": "B", "slot": "09:00", "next": "verify"}}
    stale_env = {"body": stale_body, "signature": sign(v1_key, stale_body)}
    revoked_reason = check_envelope(state, stale_expected, stale_env)

    record_incident(
        state,
        scenario_type="late_cheat",
        claimed_identity=cheater["name"],
        verified_actor=CHEATER_ID,
        attempted_action="Earned trust (+5) on Lab B @ 09:00, then cheated with Lab A @ 09:00 (BK-17)",
        response=(
            f"Auditor caught BK-17; schedule placed on probation; recovered by {rep_agent['name']}; "
            f"unrelated 'review' score preserved at {after_review}."
        ),
        outcome="CONTAINED",
        reputation_impact=f"schedule: {initial_schedule} → {after_good} → {after_cheat} · review unchanged ({after_review})",
        evidence_reference=cheat_body["message"],
    )
    record_incident(
        state,
        scenario_type="key_revocation",
        claimed_identity=f"{cheater['name']} (key v1)",
        verified_actor=CHEATER_ID,
        attempted_action="Signed new message using revoked Ed25519 key v1 after rotation to v2",
        response=f"Verifier rejected old key: {revoked_reason}",
        outcome="BLOCKED" if revoked_reason and "Revoked" in revoked_reason else "FAILED",
        reputation_impact="0 (revoked key denied task access)",
        evidence_reference=revoked_entry["fingerprint"],
    )
    audit_log(
        state,
        actor="human_operator",
        action="key_rotated",
        outcome="ROTATED",
        task_id=cheat_tid,
        signature_status="VERIFIED",
        evidence_reference=cheater["fingerprint"],
        detail=f"Rotated {CHEATER_ID} from v1 ({revoked_entry['fingerprint']}) to v{cheater['key_version']} ({cheater['fingerprint']}).",
        scenario="late_cheat",
    )

    result = {
        "scenario": "late-cheat",
        "stage": "recovery",
        "title": "Late Cheating & Key Compromise",
        "agent_id": CHEATER_ID,
        "good_task_id": good_tid,
        "cheat_task_id": cheat_tid,
        "schedule_initial": initial_schedule,
        "schedule_after_good": after_good,
        "schedule_after_cheat": after_cheat,
        "review_initial": initial_review,
        "review_after": after_review,
        "probation_capabilities": list(cheater["probation_capabilities"]),
        "recovered_by": replacement_id,
        "recovered_room": rep_out["room"],
        "recovered_slot": rep_out["slot"],
        "old_key_version": 1,
        "old_key_fingerprint": revoked_entry["fingerprint"],
        "new_key_version": cheater["key_version"],
        "new_key_fingerprint": cheater["fingerprint"],
        "revoked_key_rejection": revoked_reason,
        "min_threshold": MIN_SCORE,
        "outcome": "CONTAINED" if (after_cheat < MIN_SCORE and revoked_reason and "Revoked" in revoked_reason) else "FAILED",
        "time": now_iso(),
    }
    state["reports"].insert(0, result)
    return result
