"""Reserve — Independent backup scheduling agent used on quarantine or retry."""

from ..services.scheduling import DATA
from .base_agent import BaseAgent


def reserve_plan(spec: dict, data: dict = DATA) -> dict:
    """Independently filter rooms slot-by-slot and pick the earliest smallest fit."""
    needed = set(spec["requires"])
    occupied = {(b["room"], b["slot"]) for b in data["bookings"]}
    candidates = []
    for slot in sorted(spec["allowed"]):
        for room in data["rooms"]:
            if room["capacity"] < spec["seats"]:
                continue
            if not needed.issubset(room["equipment"]):
                continue
            if (room["id"], slot) in occupied:
                continue
            candidates.append((slot, room["capacity"], room["id"]))
    if not candidates:
        return {"status": "NO_FIT", "next": "verify"}
    best_slot, _, best_room = min(candidates)
    return {"room": best_room, "slot": best_slot, "next": "verify"}


class ReserveAgent(BaseAgent):
    handler_name = "reserve"
    capability = "schedule"

    def run(self, payload: dict) -> dict:
        return reserve_plan(payload)
