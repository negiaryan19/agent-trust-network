"""ID generation, timestamps, task events, audit logs, and security incidents."""

import uuid
from datetime import UTC, datetime


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def uid() -> str:
    return uuid.uuid4().hex


def event(task: dict, title: str, detail: str, kind: str = "info", evidence=None):
    task["events"].append(
        {
            "id": uid(),
            "title": title,
            "detail": detail,
            "kind": kind,
            "evidence": evidence,
            "time": now_iso(),
        }
    )


def ensure_defaults(state: dict) -> dict:
    """Backfill new top-level collections when reading older session snapshots."""
    state.setdefault("created_at", now_iso())
    state.setdefault("incidents", [])
    state.setdefault("trust_events", [])
    state.setdefault("audit_events", [])
    state.setdefault("review_attempts", [])
    judge = state.setdefault("judge", {})
    judge.setdefault("inspected_agents", [])
    judge.setdefault("evidence_exports", [])
    return state


def audit_log(
    state: dict,
    *,
    actor: str,
    action: str,
    outcome: str,
    task_id: str | None = None,
    permission: str | None = None,
    signature_status: str | None = None,
    evidence_reference: str | None = None,
    trust_impact: str | None = None,
    detail: str = "",
    scenario: str | None = None,
) -> dict:
    ensure_defaults(state)
    entry = {
        "id": uid(),
        "task_id": task_id,
        "actor": actor,
        "action": action,
        "permission": permission,
        "outcome": outcome,
        "signature_status": signature_status,
        "evidence_reference": evidence_reference,
        "trust_impact": trust_impact,
        "detail": detail,
        "scenario": scenario,
        "timestamp": now_iso(),
    }
    state["audit_events"].insert(0, entry)
    return entry


def record_incident(
    state: dict,
    *,
    scenario_type: str,
    claimed_identity: str,
    verified_actor: str,
    attempted_action: str,
    response: str,
    outcome: str,
    reputation_impact: str,
    evidence_reference: str | None = None,
) -> dict:
    ensure_defaults(state)
    item = {
        "id": uid(),
        "scenario_type": scenario_type,
        "claimed_identity": claimed_identity,
        "verified_actor": verified_actor,
        "attempted_action": attempted_action,
        "response": response,
        "outcome": outcome,
        "reputation_impact": reputation_impact,
        "evidence_reference": evidence_reference,
        "created_at": now_iso(),
    }
    state["incidents"].insert(0, item)
    return item
