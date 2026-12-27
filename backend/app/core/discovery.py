"""Dynamic capability discovery engine (strict filtering before deterministic ranking)."""

from ..identity.signatures import valid
from .policy import MIN_SCORE, TOOLS


def discover(
    agents: dict,
    skill: str,
    blocked: list[str],
    allow_proxy: bool,
    *,
    min_score: int | None = None,
    required_permission: str | None = None,
    exclude_self_of: str | None = None,
):
    threshold = MIN_SCORE if min_score is None else min_score
    needed_permission = required_permission or TOOLS[skill]
    rows = []
    for uid, a in agents.items():
        score = a["scores"].get(skill, 0)
        declared_caps = a.get("capabilities") or [a["skill"]]
        has_skill = skill in declared_caps
        has_perm = needed_permission in a["permissions"]
        is_verified = bool(a.get("enrolment")) and valid(
            a["public"], a["enrolment"]["body"], a["enrolment"]["signature"]
        )
        is_approved = bool(a["approved"])
        not_quarantined = not a["quarantined"]
        is_external_unconnected = bool(a.get("external_key"))
        is_available = (
            bool(a["online"])
            and not is_external_unconnected
            and not (a["handler"] == "fault" and not allow_proxy)
        )
        not_self = uid != exclude_self_of
        meets_trust = score >= threshold

        reasons = []
        if not is_verified:
            reasons.append("identity unverified")
        if not has_skill:
            reasons.append("different capability")
        if not has_perm:
            reasons.append("permission missing")
        if not is_approved:
            reasons.append("unapproved owner")
        if not not_quarantined:
            reasons.append("quarantined")
        if is_external_unconnected:
            reasons.append("external signing endpoint not connected")
        elif not is_available:
            reasons.append("offline for this run")
        if not not_self:
            reasons.append("cannot verify own work")
        elif uid in blocked:
            reasons.append("excluded for this attempt")
        if not meets_trust:
            reasons.append(f"below {threshold}")

        rows.append(
            {
                "id": uid,
                "name": a["name"],
                "score": score,
                "reasons": reasons,
                "checks": {
                    "identity_verified": is_verified,
                    "owner_approved": is_approved,
                    "capability_match": has_skill,
                    "permission_granted": has_perm,
                    "available": is_available,
                    "not_quarantined": not_quarantined,
                    "not_excluded": not_self and (uid not in blocked),
                    "meets_trust": meets_trust,
                },
            }
        )

    eligible = sorted(
        (r for r in rows if not r["reasons"]), key=lambda r: (-r["score"], r["id"])
    )
    winner = eligible[0]["id"] if eligible else None
    for row in rows:
        if row["id"] == winner:
            row["status"] = "selected"
        elif not row["reasons"]:
            row["status"] = "eligible"
        else:
            row["status"] = "excluded"
    return winner, rows
