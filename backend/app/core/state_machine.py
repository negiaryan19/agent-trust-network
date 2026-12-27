"""Observable task lifecycle states and transition helpers."""

ACTIVE_STATES = ("RUNNING", "AWAITING_APPROVAL")
TERMINAL_STATES = ("COMPLETED", "REJECTED", "STOPPED", "FAILED", "NEEDS_CLARIFICATION")

ALL_STATES = (
    "CREATED",
    "DISCOVERING",
    "RUNNING",
    "VERIFYING",
    "RETRYING",
    "AWAITING_APPROVAL",
    "COMPLETED",
    "REJECTED",
    "STOPPED",
    "FAILED",
    "NEEDS_CLARIFICATION",
)


def has_active_task(state: dict) -> bool:
    return any(t["status"] in ACTIVE_STATES for t in state["tasks"])
