"""Planner — Constraint-based scheduling optimization agent."""

from ..services.scheduling import DATA
from .base_agent import BaseAgent


def plan(spec: dict, data: dict = DATA) -> dict:
    busy = {(b["room"], b["slot"]) for b in data["bookings"]}
    options = [
        (slot, r["capacity"], r["id"])
        for slot in spec["allowed"]
        for r in data["rooms"]
        if r["capacity"] >= spec["seats"]
        and set(spec["requires"]) <= set(r["equipment"])
        and (r["id"], slot) not in busy
    ]
    if not options:
        return {"status": "NO_FIT", "next": "verify"}
    slot, _, room = min(options)
    return {"room": room, "slot": slot, "next": "verify"}


class PlannerAgent(BaseAgent):
    handler_name = "planner"
    capability = "schedule"

    def run(self, payload: dict) -> dict:
        return plan(payload)
