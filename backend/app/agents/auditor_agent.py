"""Auditor — Independent verification agent (own TF-IDF index + full enumeration)."""

from sklearn.feature_extraction.text import TfidfVectorizer

from ..core.policy import RANKING_POLICY, STOP_WORDS
from ..services.scheduling import DATA
from .base_agent import BaseAgent
from .scout_agent import match_activity

AUDITOR_ACTIVITIES = DATA["activities"]
AUDITOR_VECTOR = TfidfVectorizer(stop_words=STOP_WORDS)
AUDITOR_INDEX = AUDITOR_VECTOR.fit_transform(a["text"] for a in AUDITOR_ACTIVITIES)


def audit(req: dict, proposal: dict, data: dict = DATA) -> dict:
    """Re-read original requirements and approved records independently of Planner."""
    if data is DATA:
        act_vec, act_idx, acts = AUDITOR_VECTOR, AUDITOR_INDEX, AUDITOR_ACTIVITIES
    else:
        acts = data["activities"]
        act_vec = TfidfVectorizer(stop_words=STOP_WORDS)
        act_idx = act_vec.fit_transform(a["text"] for a in acts)

    activity, _, act_err = match_activity(req["text"], act_vec, act_idx, acts)
    if not activity:
        return {
            "valid": False,
            "evidence": act_err or "Activity is ambiguous.",
            "excluded": [],
            "conflicts": [],
            "checks": [
                {
                    "rule": "Unambiguous activity",
                    "passed": False,
                    "detail": act_err or "Activity is ambiguous.",
                }
            ],
            "best_fit": None,
            "proposed": proposal,
            "false_no_fit": False,
            "ranking_policy": RANKING_POLICY,
        }

    equipment = activity["requires"]
    viable = []
    reasons = []
    proposed_room = proposal.get("room") if isinstance(proposal, dict) else None
    proposed_slot = proposal.get("slot") if isinstance(proposal, dict) else None
    proposed_status = proposal.get("status") if isinstance(proposal, dict) else None
    proposed_conflicts = []
    proposed_room_obj = next(
        (r for r in data["rooms"] if r["id"] == proposed_room), None
    )

    for room in data["rooms"]:
        for slot in data["slots"]:
            if slot not in req["allowed"]:
                continue
            failures = []
            slot_conflicts = []
            if room["capacity"] < req["seats"]:
                failures.append(
                    f"insufficient seats ({room['capacity']} < {req['seats']})"
                )
            missing_eq = [e for e in equipment if e not in room["equipment"]]
            if missing_eq:
                failures.append("missing equipment: " + ", ".join(missing_eq))
            for booking in data["bookings"]:
                if room["id"] == booking["room"] and slot == booking["slot"]:
                    failures.append("conflict with " + booking["id"])
                    slot_conflicts.append(booking["id"])
            if room["id"] == proposed_room and slot == proposed_slot:
                proposed_conflicts.extend(slot_conflicts)
            if failures:
                reasons.append(f"{room['id']} · {slot} — {', '.join(failures)}")
            else:
                viable.append((slot, room["capacity"], room["id"]))

    viable.sort()
    has_conflicting_fields = (
        proposed_status == "NO_FIT" and ("room" in proposal or "slot" in proposal)
    )
    false_no_fit = bool(viable) and proposed_status == "NO_FIT"

    if not viable:
        best_fit = None
        ok = (
            not has_conflicting_fields
            and proposal == {"status": "NO_FIT", "next": "verify"}
        )
        why = "No suitable room in the allowed slots."
        checks = [
            {
                "rule": "Allowed time range",
                "passed": True,
                "detail": f"Checked slots: {', '.join(req['allowed'])}",
            },
            {
                "rule": "Feasibility verification",
                "passed": ok,
                "detail": (
                    "Confirmed no room satisfies capacity, equipment, and calendar constraints."
                    if ok
                    else "Proposal did not accurately report NO_FIT."
                ),
            },
        ]
    else:
        time, seats, rid = viable[0]
        best_fit = {"room": rid, "slot": time, "capacity": seats}
        ok = (
            not has_conflicting_fields
            and proposal.get("next") == "verify"
            and proposal.get("status") is None
            and proposal.get("room") == rid
            and proposal.get("slot") == time
            and set(proposal.keys()) <= {"room", "slot", "next", "explanation"}
        )
        why = f"Best fit is Lab {rid} at {time} · {seats} seats · {', '.join(equipment)}."
        cap_ok = bool(proposed_room_obj and proposed_room_obj["capacity"] >= req["seats"])
        eq_ok = bool(
            proposed_room_obj
            and all(e in proposed_room_obj["equipment"] for e in equipment)
        )
        slot_ok = proposed_slot in req["allowed"]
        conflict_ok = bool(proposed_room_obj) and not proposed_conflicts
        rank_ok = proposed_room == rid and proposed_slot == time

        if proposed_status == "NO_FIT":
            checks = [
                {
                    "rule": "False NO_FIT detection",
                    "passed": False,
                    "detail": f"Claimed NO_FIT even though Lab {rid} at {time} is eligible.",
                }
            ]
        else:
            checks = [
                {
                    "rule": "Allowed time slot",
                    "passed": slot_ok,
                    "detail": (
                        f"Proposed {proposed_slot} in allowed {', '.join(req['allowed'])}"
                        if slot_ok
                        else f"Proposed slot {proposed_slot!r} is outside allowed {', '.join(req['allowed'])}."
                    ),
                },
                {
                    "rule": "Room capacity",
                    "passed": cap_ok,
                    "detail": (
                        f"Lab {proposed_room} holds {proposed_room_obj['capacity']} seats (need {req['seats']})."
                        if proposed_room_obj
                        else f"Unknown room {proposed_room!r}."
                    ),
                },
                {
                    "rule": "Required equipment",
                    "passed": eq_ok,
                    "detail": (
                        f"Has {', '.join(equipment)}."
                        if eq_ok
                        else f"Lab {proposed_room} missing required {', '.join(equipment)}."
                    ),
                },
                {
                    "rule": "No booking conflict",
                    "passed": conflict_ok,
                    "detail": (
                        f"No reservations on Lab {proposed_room} at {proposed_slot}."
                        if conflict_ok
                        else (
                            f"Conflict detected: {', '.join(proposed_conflicts)} at Lab {proposed_room} {proposed_slot}."
                            if proposed_conflicts
                            else "Room unavailable or invalid."
                        )
                    ),
                },
                {
                    "rule": "Ranking policy",
                    "passed": rank_ok and not has_conflicting_fields,
                    "detail": (
                        f"Matches best fit Lab {rid} at {time}."
                        if (rank_ok and not has_conflicting_fields)
                        else f"Policy requires Lab {rid} at {time} ({seats} seats), not Lab {proposed_room} at {proposed_slot}."
                    ),
                },
            ]

    return {
        "valid": ok,
        "evidence": why,
        "excluded": reasons,
        "conflicts": proposed_conflicts,
        "checks": checks,
        "best_fit": best_fit,
        "proposed": proposal,
        "false_no_fit": false_no_fit,
        "ranking_policy": RANKING_POLICY,
    }


class AuditorAgent(BaseAgent):
    handler_name = "auditor"
    capability = "verify"

    def run(self, payload: dict) -> dict:
        return audit(payload["request"], payload["proposal"])
