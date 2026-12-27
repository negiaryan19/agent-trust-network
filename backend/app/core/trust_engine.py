"""Idempotent capability-specific trust engine (bounded 0–100)."""

from ..services.event_service import audit_log, ensure_defaults, event, now_iso, uid


def update_trust(state: dict, task: dict, artifact: dict, delta: int, reason: str | None = None):
    ensure_defaults(state)
    body = artifact["body"]
    actor, skill = body["actor"], body["step"]
    kind = "reward" if delta > 0 else "penalty"
    token = [task["id"], actor, skill, kind]
    if token in state["credits"]:
        return
    state["credits"].append(token)
    agent = state["agents"][actor]
    old = agent["scores"][skill]
    new = max(0, min(100, old + delta))
    agent["scores"][skill] = new
    actual_delta = new - old
    why = reason or (
        "Verified and human-approved task contribution"
        if delta > 0
        else "Verified incorrect scheduling proposal"
    )
    event_key = f"{task['id']}:{actor}:{skill}:{kind}"
    ts = now_iso()
    state["trust_events"].insert(
        0,
        {
            "id": uid(),
            "agent_id": actor,
            "agent_name": agent["name"],
            "capability": skill,
            "task_id": task["id"],
            "artifact_id": body["message"],
            "previous_score": old,
            "delta": actual_delta,
            "new_score": new,
            "reason": why,
            "event_key": event_key,
            "created_at": ts,
        },
    )
    event(
        task,
        agent["name"] + " · " + skill,
        f"Trust {old} → {new} ({actual_delta:+})",
        "ok" if delta > 0 else "warn",
        {
            "actor": actor,
            "skill": skill,
            "before": old,
            "after": new,
            "artifact": body["message"],
            "reason": why,
        },
    )
    audit_log(
        state,
        actor="trust_engine",
        action="trust_reward" if delta > 0 else "trust_penalty",
        outcome="UPDATED",
        task_id=task["id"],
        permission="system_trust_engine",
        signature_status="VERIFIED",
        evidence_reference=body["message"],
        trust_impact=f"{agent['name']} {skill}: {old} → {new} ({actual_delta:+})",
        detail=why,
        scenario="bad_work" if task.get("bad") and delta < 0 else None,
    )
