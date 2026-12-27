"""Agent handler dispatch factory and strict handoff schema validation."""

from .auditor_agent import AuditorAgent
from .planner_agent import PlannerAgent
from .reserve_agent import ReserveAgent
from .scout_agent import ACTIVITIES, ScoutAgent

_AGENTS = {
    "scout": ScoutAgent(),
    "planner": PlannerAgent(),
    "reserve": ReserveAgent(),
    "auditor": AuditorAgent(),
}


def work(handler: str, payload: dict) -> dict:
    if handler == "fault":
        # Controlled bad-work test agent: proposes Lab A @ 09:00 (conflicts with BK-17)
        return {"room": "A", "slot": "09:00", "next": "verify"}
    agent = _AGENTS.get(handler)
    if not agent:
        raise ValueError("Unsupported handler")
    return agent.run(payload)


def valid_handoff(step: str, output: dict, request: dict) -> bool:
    """Prevent a validly signed message from skipping steps or altering constraints."""
    if not isinstance(output, dict):
        return False
    if step == "interpret":
        if output.get("status") == "NEEDS_CLARIFICATION":
            return isinstance(output.get("reason"), str)
        return (
            output.get("next") == "schedule"
            and output.get("seats") == request["seats"]
            and output.get("allowed") == request["allowed"]
            and any(
                a["id"] == output.get("activity")
                and a["requires"] == output.get("requires")
                for a in ACTIVITIES
            )
        )
    if step == "schedule":
        if output.get("next") != "verify":
            return False
        if output.get("status") == "NO_FIT":
            return "room" not in output and "slot" not in output
        return (
            isinstance(output.get("room"), str)
            and isinstance(output.get("slot"), str)
            and "status" not in output
        )
    return (
        step == "verify"
        and isinstance(output.get("valid"), bool)
        and isinstance(output.get("evidence"), str)
        and isinstance(output.get("excluded"), list)
        and all(isinstance(x, str) for x in output["excluded"])
    )
