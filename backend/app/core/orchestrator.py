"""Central task orchestrator coordinating signed multi-agent collaboration."""

from ..agents.agent_factory import valid_handoff, work
from ..identity.signatures import digest, sign
from ..services.event_service import (
    audit_log,
    ensure_defaults,
    event,
    now_iso,
    record_incident,
    uid,
)
from .discovery import discover
from .policy import MAX_RETRIES, MIN_SCORE, PENALTY, REWARD, TOOLS
from .recovery import schedule_recovery
from .state_machine import ACTIVE_STATES, has_active_task
from .trust_engine import update_trust
from .verification import check_envelope

check = check_envelope
change = update_trust


def get_task(state: dict, tid: str) -> dict:
    for task in state["tasks"]:
        if task["id"] == tid:
            return task
    raise ValueError("Unknown task")


def start(state: dict, req: dict, bad: bool = False, manual: bool = False, ai_info=None) -> dict:
    ensure_defaults(state)
    if has_active_task(state):
        raise ValueError("Finish the active request first.")
    ts = now_iso()
    t = {
        "id": uid(),
        "request": req,
        "status": "RUNNING",
        "step": "interpret",
        "attempt": 1,
        "blocked": [],
        "events": [],
        "artifacts": [],
        "accepted": {},
        "manual": manual,
        "bad": bad,
        "assignment": None,
        "created_at": ts,
        "updated_at": ts,
        "stopped_at": None,
        "ai_mode": ai_info or {"mode": "offline", "provider": "offline"},
    }
    state["tasks"].insert(0, t)
    event(
        t,
        "Request opened",
        f"{req['text']} · {req['seats']} seats · {', '.join(req['allowed'])}",
        evidence=req,
    )
    audit_log(
        state,
        actor="human_operator",
        action="task_created",
        outcome="RUNNING",
        task_id=t["id"],
        detail=f"{req['text']} · {req['seats']} seats · {', '.join(req['allowed'])}",
        scenario="bad_work" if bad else None,
    )
    return t


def dispatch(state: dict, t: dict):
    ensure_defaults(state)
    if t["status"] != "RUNNING" or t["assignment"]:
        return None
    step = t["step"]
    blocked = list(t["blocked"])
    exclude_self_of = t["proposal"]["body"]["actor"] if step == "verify" else None
    actor, rows = discover(
        state["agents"],
        step,
        blocked,
        t["bad"],
        exclude_self_of=exclude_self_of,
    )
    if actor is None:
        t["status"] = "FAILED"
        t["updated_at"] = now_iso()
        event(t, "No eligible worker", step, "warn", rows)
        audit_log(
            state,
            actor="discovery_engine",
            action="discovery_failed",
            outcome="FAILED",
            task_id=t["id"],
            detail=f"No eligible agent for capability '{step}'.",
            scenario="bad_work" if t.get("bad") else None,
        )
        return None
    a = state["agents"][actor]
    if step == "interpret":
        payload = t["request"]
    elif step == "schedule":
        payload = t["accepted"]["interpret"]["body"]["output"]
    else:
        payload = {"request": t["request"], "proposal": t["proposal"]["body"]["output"]}
    assignment = {
        "task": t["id"],
        "step": step,
        "attempt": t["attempt"],
        "actor": actor,
        "input": digest(payload),
        "message": uid(),
    }
    if a.get("external_endpoint"):
        assignment["issued_at"] = now_iso()
    t["assignment"] = assignment
    t["updated_at"] = now_iso()
    event(
        t,
        a["name"] + " selected",
        f"{step} · trust {a['scores'][step]} · {TOOLS[step]}",
        evidence={
            "winner": actor,
            "min_score": MIN_SCORE,
            "rank": "score descending, ID ascending",
            "candidates": rows,
        },
    )
    audit_log(
        state,
        actor="discovery_engine",
        action=f"agent_discovered:{step}",
        outcome="SELECTED",
        task_id=t["id"],
        permission=TOOLS[step],
        evidence_reference=assignment["message"],
        detail=f"Selected {a['name']} ({actor}) with trust {a['scores'][step]} (attempt {t['attempt']}).",
        scenario="bad_work" if t.get("bad") else None,
    )
    return assignment, a["handler"], payload


def execute(registry, job, *, key_id: str | None = None) -> dict:
    assignment, handler, payload = job
    output = work(handler, payload)
    body = {**assignment, "output": output}
    return {"body": body, "signature": sign(registry.key(key_id or body["actor"]), body)}


def record_external_failure(
    state: dict,
    t: dict,
    assignment: dict,
    err_message: str,
    err_code: str,
    *,
    recover: bool,
) -> bool:
    """Record external execution failure, mark agent unavailable, and optionally recover."""
    ensure_defaults(state)
    actor = assignment["actor"]
    a = state["agents"].get(actor)
    name = a["name"] if a else actor
    t["blocked"].append(actor)
    t["assignment"] = None
    t["updated_at"] = now_iso()

    if a:
        if recover:
            a["health_ok"] = False
            a["health_checked_at"] = now_iso()
            a["external_unavailable_reason"] = err_message
        a["failed_tasks"] = a.get("failed_tasks", 0) + 1
        a.setdefault("security_events", []).append(
            {
                "type": "external_unavailable" if recover else "external_protocol_violation",
                "task_id": t["id"],
                "code": err_code,
                "detail": err_message,
                "time": now_iso(),
            }
        )

    event(
        t,
        f"{name} unavailable" if recover else f"{name} response rejected",
        err_message,
        "warn",
        {"actor": actor, "code": err_code, "message": assignment["message"]},
    )
    record_incident(
        state,
        scenario_type="external_timeout" if recover else "external_protocol_violation",
        claimed_identity=name,
        verified_actor=actor,
        attempted_action=f"Remote '{assignment['step']}' execution on task {t['id'][:8]}",
        response=(
            f"Marked temporarily unavailable ({err_code}); excluding from task retry"
            if recover
            else f"Rejected remote response ({err_code}): {err_message}"
        ),
        outcome="UNAVAILABLE_FALLBACK" if recover else "BLOCKED",
        reputation_impact="0 (no score penalty on transport timeout)" if recover else "0 (response discarded)",
        evidence_reference=assignment["message"],
    )
    audit_log(
        state,
        actor=actor,
        action="external_execution_failed",
        outcome="UNAVAILABLE" if recover else "REJECTED",
        task_id=t["id"],
        permission=TOOLS[assignment["step"]],
        signature_status="FAILED" if err_code == "invalid_signature" else "CHECKED",
        evidence_reference=assignment["message"],
        detail=err_message,
    )

    if recover and t["attempt"] <= MAX_RETRIES:
        t["attempt"] += 1
        event(
            t,
            "Automatic fallback triggered",
            f"Rediscovering another eligible agent for '{assignment['step']}' (attempt {t['attempt']}).",
            "info",
        )
        audit_log(
            state,
            actor="recovery_engine",
            action="external_fallback_retry",
            outcome="RETRYING",
            task_id=t["id"],
            detail=f"Excluded unavailable external agent {actor}; retrying attempt {t['attempt']}.",
        )
        return True

    t["status"] = "FAILED"
    return False


def receive(state: dict, t: dict, env: dict) -> bool:
    ensure_defaults(state)
    if t["status"] != "RUNNING" or not t["assignment"]:
        return False
    reason = check_envelope(state, t["assignment"], env)
    if not reason and not valid_handoff(
        t["step"], env["body"].get("output"), t["request"]
    ):
        reason = "Invalid handoff schema"
    if reason:
        event(t, "Result refused", reason, "warn")
        audit_log(
            state,
            actor=env.get("body", {}).get("actor", "unknown"),
            action="artifact_refused",
            outcome="REJECTED",
            task_id=t["id"],
            signature_status="FAILED" if reason == "Invalid signature" else "CHECKED",
            evidence_reference=env.get("body", {}).get("message"),
            detail=reason,
        )
        return False
    body = env["body"]
    agent_rec = state["agents"][body["actor"]]
    env_stored = {
        **env,
        "received_at": now_iso(),
        "key_version": int(agent_rec.get("key_version", 1)),
    }
    state["seen"].append(body["message"])
    t["artifacts"].append(env_stored)
    t["assignment"] = None
    t["updated_at"] = now_iso()
    step = body["step"]
    out = body["output"]
    agent = state["agents"][body["actor"]]
    name = agent["name"]

    if step == "interpret":
        if out.get("status") == "NEEDS_CLARIFICATION":
            t["status"] = "NEEDS_CLARIFICATION"
            event(t, "Clarification needed", out["reason"], "warn", env_stored)
            audit_log(
                state,
                actor=body["actor"],
                action="interpret_request",
                outcome="NEEDS_CLARIFICATION",
                task_id=t["id"],
                permission=TOOLS[step],
                signature_status="VERIFIED",
                evidence_reference=body["message"],
                detail=out["reason"],
            )
            return True
        t["accepted"][step] = env_stored
        event(
            t,
            name + " interpreted the request",
            f"{out['activity']} · {out['seats']} seats · {', '.join(out['requires'])}",
            "ok",
            env_stored,
        )
        audit_log(
            state,
            actor=body["actor"],
            action="interpret_request",
            outcome="ACCEPTED",
            task_id=t["id"],
            permission=TOOLS[step],
            signature_status="VERIFIED",
            evidence_reference=body["message"],
            detail=f"Matched {out['activity']} (cosine {out.get('similarity', 'n/a')}) → {out['seats']} seats.",
            scenario="bad_work" if t.get("bad") else None,
        )
        t["step"] = out["next"]
    elif step == "schedule":
        t["proposal"] = env_stored
        label = (
            "No fit proposed"
            if "room" not in out
            else f"Lab {out['room']} at {out['slot']}"
        )
        event(
            t,
            name + " proposed a schedule",
            label + " · signature valid",
            "info",
            env_stored,
        )
        audit_log(
            state,
            actor=body["actor"],
            action="submit_schedule",
            outcome="SUBMITTED",
            task_id=t["id"],
            permission=TOOLS[step],
            signature_status="VERIFIED",
            evidence_reference=body["message"],
            detail=f"{label} (attempt {body['attempt']}). Awaiting independent audit.",
            scenario="bad_work" if t.get("bad") else None,
        )
        t["step"] = out["next"]
    else:
        proposal = t["proposal"]
        prop_actor = proposal["body"]["actor"]
        prop_agent = state["agents"][prop_actor]
        if not out["valid"]:
            t["blocked"].append(prop_actor)
            p = proposal["body"]["output"]
            conflict = next(
                (
                    r
                    for r in out["excluded"]
                    if r.startswith(f"{p.get('room')} · {p.get('slot')} —")
                ),
                out["evidence"],
            )
            prop_agent["failed_tasks"] = prop_agent.get("failed_tasks", 0) + 1
            prop_agent.setdefault("verification_history", []).append(
                {
                    "task_id": t["id"],
                    "artifact_id": proposal["body"]["message"],
                    "verdict": "REJECTED",
                    "detail": conflict,
                    "time": now_iso(),
                }
            )
            old_score = prop_agent["scores"]["schedule"]
            event(t, "Proposal rejected", conflict, "warn", env_stored)
            update_trust(
                state,
                t,
                proposal,
                -PENALTY,
                reason=f"Independent audit rejected Lab {p.get('room')} at {p.get('slot')}: {conflict}",
            )
            new_score = prop_agent["scores"]["schedule"]
            conflicts_list = out.get("conflicts") or []
            prop_agent.setdefault("security_events", []).append(
                {
                    "type": "bad_work",
                    "task_id": t["id"],
                    "detail": conflict,
                    "penalty": new_score - old_score,
                    "time": now_iso(),
                }
            )
            record_incident(
                state,
                scenario_type="bad_work",
                claimed_identity=prop_agent["name"],
                verified_actor=prop_agent["name"],
                attempted_action=(
                    f"Proposed Lab {p.get('room')} at {p.get('slot')} "
                    f"(identity valid, signed by {prop_actor})"
                ),
                response=(
                    "Auditor rejected proposal"
                    + (f" ({', '.join(conflicts_list)})" if conflicts_list else "")
                    + f"; excluded {prop_agent['name']} from retry"
                ),
                outcome="REJECTED_AND_PENALIZED",
                reputation_impact=f"{prop_agent['name']} schedule: {old_score} → {new_score} ({new_score - old_score:+})",
                evidence_reference=proposal["body"]["message"],
            )
            audit_log(
                state,
                actor=body["actor"],
                action="verify_proposal",
                outcome="REJECTED",
                task_id=t["id"],
                permission=TOOLS[step],
                signature_status="VERIFIED",
                evidence_reference=body["message"],
                trust_impact=f"{prop_agent['name']} schedule: {old_score} → {new_score}",
                detail=conflict,
                scenario="bad_work" if t.get("bad") else None,
            )
            schedule_recovery(state, t, prop_agent["name"], prop_actor)
        else:
            t["accepted"].update(schedule=proposal, verify=env_stored)
            t["status"] = "AWAITING_APPROVAL"
            prop_agent.setdefault("verification_history", []).append(
                {
                    "task_id": t["id"],
                    "artifact_id": proposal["body"]["message"],
                    "verdict": "PASSED",
                    "detail": out["evidence"],
                    "time": now_iso(),
                }
            )
            event(t, "Independent check passed", out["evidence"], "ok", env_stored)
            audit_log(
                state,
                actor=body["actor"],
                action="verify_proposal",
                outcome="PASSED",
                task_id=t["id"],
                permission=TOOLS[step],
                signature_status="VERIFIED",
                evidence_reference=body["message"],
                detail=out["evidence"],
                scenario="bad_work" if t.get("bad") else None,
            )
    return True


def decide(state: dict, t: dict, action: str, reason: str):
    ensure_defaults(state)
    target = {"approve": "COMPLETED", "reject": "REJECTED", "stop": "STOPPED"}[action]
    if t["status"] == target:
        return
    if t["status"] != "AWAITING_APPROVAL" and not (
        action == "stop" and t["status"] == "RUNNING"
    ):
        raise ValueError("Decision is unavailable in this state.")
    if action == "reject" and not reason.strip():
        raise ValueError("Give a reason for rejecting this proposal.")
    if action == "approve":
        for item in t["accepted"].values():
            a = state["agents"][item["body"]["actor"]]
            if a["quarantined"] or not a["approved"]:
                raise ValueError("A contributor has been blocked.")
            already = [
                t["id"],
                item["body"]["actor"],
                item["body"]["step"],
                "reward",
            ] in state["credits"]
            update_trust(state, t, item, REWARD)
            if not already:
                a["completed_tasks"] = a.get("completed_tasks", 0) + 1
        t["final"] = t["accepted"]["schedule"]["body"]["output"]
    elif action == "reject":
        t["rejection_reason"] = reason.strip()
    elif action == "stop":
        t["stopped_at"] = now_iso()
    t["status"] = target
    t["assignment"] = None
    t["updated_at"] = now_iso()
    event(
        t,
        "Human decision · " + action,
        reason or "Local operator",
        "ok" if action == "approve" else "warn",
    )
    audit_log(
        state,
        actor="human_operator",
        action=f"human_{action}",
        outcome=target,
        task_id=t["id"],
        detail=reason or "Local operator decision.",
        scenario="bad_work" if t.get("bad") else None,
    )


def toggle(state: dict, actor: str, blocked: bool):
    ensure_defaults(state)
    a = state["agents"].get(actor)
    if not a:
        raise ValueError("Unknown worker")
    a["quarantined"] = blocked
    label = "quarantined" if blocked else "restored"
    a.setdefault("security_events", []).append(
        {"type": label, "detail": f"Operator {label} agent.", "time": now_iso()}
    )
    state["reports"].insert(
        0,
        {
            "title": a["name"] + (" quarantined" if blocked else " restored"),
            "detail": "Operator changed discovery eligibility.",
            "actor": actor,
            "time": now_iso(),
        },
    )
    audit_log(
        state,
        actor="human_operator",
        action=f"agent_{label}",
        outcome="QUARANTINED" if blocked else "RESTORED",
        detail=f"Operator {label} {a['name']} ({actor}).",
    )
    if blocked:
        record_incident(
            state,
            scenario_type="quarantine",
            claimed_identity=a["name"],
            verified_actor="human_operator",
            attempted_action=f"Agent {a['name']} quarantined by operator",
            response="Removed from discovery; active workflows involving agent stopped",
            outcome="CONTAINED",
            reputation_impact="0 (no score penalty on manual quarantine)",
            evidence_reference=actor,
        )
        for t in state["tasks"]:
            used = [e["body"]["actor"] for e in t["artifacts"]] + [
                (t["assignment"] or {}).get("actor")
            ]
            if t["status"] in ACTIVE_STATES and actor in used:
                decide(state, t, "stop", "Quarantined " + a["name"])
