"""Mandatory Attack 3 — Bad work eligibility check through normal discovery."""

from ..core.discovery import discover
from .test_agents import BAD_WORK_AGENT_ID


def ensure_proxy_ranks_first(state: dict):
    winner, _ = discover(state["agents"], "schedule", [], True)
    if winner != BAD_WORK_AGENT_ID:
        raise ValueError(
            "Proxy no longer ranks first. Use Fresh demo to isolate a new test."
        )
