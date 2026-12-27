"""Mandatory Attack 1 — Identity impersonation using the normal verifier."""

from ..core.orchestrator import check
from ..identity.signatures import sign
from ..services.event_service import audit_log, ensure_defaults, now_iso, record_incident, uid
from .test_agents import IMPERSONATOR_ID, VICTIM_ID


def run_impersonation(state: dict, registry) -> dict:
    ensure_defaults(state)
    scout_before = state["agents"][VICTIM_ID]["scores"]["interpret"]
    expected = {
        "task": uid(),
        "step": "interpret",
        "attempt": 1,
        "actor": VICTIM_ID,
        "input": "test challenge",
        "message": uid(),
    }
    body = dict(**expected, output={"claim": "Scout"})
    env = {"body": body, "signature": sign(registry.key(IMPERSONATOR_ID), body)}
    reason = check(state, expected, env)
    rejected = bool(reason)
    scout_after = state["agents"][VICTIM_ID]["scores"]["interpret"]
    # Keep state["agents"] untouched so the genuine victim identity is unaffected
    record_incident(
        state,
        scenario_type="impersonation",
        claimed_identity="Scout (scout)",
        verified_actor="Copy (copy)",
        attempted_action="Submitted interpret message claiming identity 'scout' signed with Copy's key",
        response=f"Normal Ed25519 verifier returned: {reason or 'Accepted'} · Task access denied",
        outcome="BLOCKED" if rejected else "FAILED",
        reputation_impact=f"0 (Scout unchanged at {scout_after})",
        evidence_reference=expected["message"],
    )
    audit_log(
        state,
        actor=IMPERSONATOR_ID,
        action="impersonation_attempt",
        outcome="BLOCKED" if rejected else "BREACH",
        task_id=expected["task"],
        signature_status="FAILED" if rejected else "VERIFIED",
        evidence_reference=expected["message"],
        trust_impact=f"Scout unchanged ({scout_before} → {scout_after})",
        detail=f"Claimed 'scout' using Copy's signing key. Verifier: {reason}.",
        scenario="impersonation",
    )
    result = {
        "scenario": "impersonation",
        "title": "Identity check",
        "detail": (reason or "Unexpected acceptance") + " · Scout trust unchanged",
        "claimed_identity": "Scout",
        "test_participant": "Copy",
        "identity_verification": "Failed" if rejected else "Passed",
        "reason": reason,
        "task_access": "Denied" if rejected else "Granted",
        "scout_trust_before": scout_before,
        "scout_trust_after": scout_after,
        "rejected": rejected,
        "envelope": env,
        "signer": IMPERSONATOR_ID,
        "delta": 0,
        "time": now_iso(),
    }
    state["reports"].insert(0, result)
    return result
