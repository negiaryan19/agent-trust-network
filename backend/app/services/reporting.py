"""Canonical, Ed25519-signed evidence bundle builder (never includes private keys)."""

from copy import deepcopy

from ..ai.provider import get_ai_status
from ..identity.authorization import public_agent
from ..identity.signatures import digest, sign
from .event_service import now_iso


def build_export_payload(state: dict, registry) -> dict:
    """Build a canonical signed evidence bundle verifiable offline via scripts/verify_evidence.py."""
    exported_at = now_iso()
    agents_clean = {aid: public_agent(a) for aid, a in state["agents"].items()}
    enrolment_proofs = {
        aid: deepcopy(a["enrolment"])
        for aid, a in agents_clean.items()
        if isinstance(a.get("enrolment"), dict)
    }
    tasks = deepcopy(state["tasks"])
    reviews = deepcopy(state.get("reviews", []))
    review_attempts = deepcopy(state.get("review_attempts", []))
    trust_events = deepcopy(state.get("trust_events", []))
    incidents = deepcopy(state.get("incidents", []))
    audit_events = deepcopy(state.get("audit_events", []))

    payload = {
        "exported_at": exported_at,
        "session_id": state["id"],
        "synthetic_data_only": True,
        "ai_status": get_ai_status(),
        "agents": agents_clean,
        "enrolment_proofs": enrolment_proofs,
        "tasks": tasks,
        "reviews": reviews,
        "review_attempts": review_attempts,
        "trust_events": trust_events,
        "incidents": incidents,
        "audit_events": audit_events,
    }
    net_id = registry.keys.network_identity()
    artifact_count = sum(len(t.get("artifacts", [])) for t in tasks)
    manifest = {
        "bundle_version": "1.0",
        "format": "relay-signed-evidence",
        "session_id": state["id"],
        "exported_at": exported_at,
        "synthetic_data_only": True,
        "payload_sha256": digest(payload),
        "network_identity": net_id,
        "counts": {
            "agents": len(agents_clean),
            "enrolment_proofs": len(enrolment_proofs),
            "tasks": len(tasks),
            "artifacts": artifact_count,
            "reviews": len(reviews),
            "review_attempts": len(review_attempts),
            "trust_events": len(trust_events),
            "incidents": len(incidents),
            "audit_events": len(audit_events),
        },
    }
    manifest_signature = sign(registry.keys.network_key(), manifest)
    return {
        "bundle_version": "1.0",
        "manifest": manifest,
        "manifest_signature": manifest_signature,
        "payload": payload,
    }
