"""Permission checks and API-safe agent serialization."""

from copy import deepcopy

from ..core.policy import TOOLS


def public_agent(agent: dict) -> dict:
    """Return an API-safe copy of an agent profile (never exposes private keys)."""
    return {
        k: deepcopy(v)
        for k, v in agent.items()
        if k not in ("private", "private_key", "secret")
    }


def has_permission(agent: dict, capability: str) -> bool:
    return (
        bool(agent.get("approved"))
        and bool(agent.get("online", True))
        and not bool(agent.get("quarantined"))
        and TOOLS[capability] in agent.get("permissions", [])
    )
