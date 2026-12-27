"""Envelope verification: Ed25519 signature, replay, assignment, and permissions."""

from ..identity.authorization import has_permission
from ..identity.signatures import valid


def check_envelope(state: dict, expected: dict, envelope: dict) -> str | None:
    body = envelope["body"]
    agent = state["agents"].get(body["actor"])
    if not agent or not valid(agent["public"], body, envelope["signature"]):
        return "Invalid signature"
    if body["message"] in state["seen"]:
        return "Duplicate message"
    if {k: v for k, v in body.items() if k != "output"} != expected:
        return "Stale or wrong assignment"
    if not has_permission(agent, body["step"]):
        return "Permission revoked"
    return None
