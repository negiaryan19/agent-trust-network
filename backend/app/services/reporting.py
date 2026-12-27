"""Sanitized evidence export builder (never includes private keys)."""

from ..ai.provider import get_ai_status
from ..identity.authorization import public_agent
from .event_service import now_iso


def build_export_payload(state: dict) -> dict:
    return {
        "exported_at": now_iso(),
        "session_id": state["id"],
        "synthetic_data_only": True,
        "ai_status": get_ai_status(),
        "agents": {aid: public_agent(a) for aid, a in state["agents"].items()},
        "tasks": state["tasks"],
        "reviews": state.get("reviews", []),
        "review_attempts": state.get("review_attempts", []),
        "trust_events": state.get("trust_events", []),
        "incidents": state.get("incidents", []),
        "audit_events": state.get("audit_events", []),
    }
