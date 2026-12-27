"""Automatic bad-work recovery helper (bounded to MAX_RETRIES)."""

from ..services.event_service import audit_log, event
from .policy import MAX_RETRIES


def schedule_recovery(state: dict, task: dict, failed_agent_name: str, failed_actor: str):
    if task["attempt"] > MAX_RETRIES:
        task["status"] = "FAILED"
        event(task, "Retry limit reached", "Human review required.", "warn")
        audit_log(
            state,
            actor="orchestrator",
            action="retry_exhausted",
            outcome="FAILED",
            task_id=task["id"],
            detail=f"Maximum automatic recovery attempts reached ({MAX_RETRIES}). Human review required.",
            scenario="bad_work" if task.get("bad") else None,
        )
        return False
    task["attempt"] += 1
    task["step"] = "schedule"
    event(
        task,
        "Searching again",
        f"Excluded {failed_agent_name} from retry; rediscovering eligible scheduler.",
    )
    audit_log(
        state,
        actor="orchestrator",
        action="automatic_recovery_started",
        outcome="RETRYING",
        task_id=task["id"],
        detail=f"Excluded {failed_actor}; starting attempt {task['attempt']}.",
        scenario="bad_work" if task.get("bad") else None,
    )
    return True
