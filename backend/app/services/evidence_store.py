"""Computed Trust Passports, dashboard KPIs, and API-safe state enrichment."""

from fastapi import HTTPException

from ..ai.provider import get_ai_status
from ..core.discovery import discover
from ..core.policy import MAX_RETRIES, MIN_SCORE, PENALTY, REWARD, TOOLS
from ..identity.authorization import public_agent
from .event_service import ensure_defaults
from .judge_service import build_judge_status
from .scheduling import DATA


def agent_is_available(a: dict) -> bool:
    if not a.get("online", True) or a.get("quarantined") or a.get("handler") == "fault":
        return False
    if a.get("external_key"):
        return bool(
            a.get("external_endpoint")
            and a.get("trial_passed")
            and a.get("health_ok")
        )
    return True


def build_passport(state: dict, agent_id: str) -> dict:
    if agent_id not in state["agents"]:
        raise HTTPException(status_code=404, detail="Unknown agent")
    base = public_agent(state["agents"][agent_id])
    trust_events = [
        te for te in state.get("trust_events", []) if te["agent_id"] == agent_id
    ]
    incidents = [
        inc
        for inc in state.get("incidents", [])
        if inc["verified_actor"] == agent_id
        or base["name"].lower() in inc["claimed_identity"].lower()
        or base["name"].lower() in inc["verified_actor"].lower()
    ]
    recent_tasks = []
    for t in state["tasks"]:
        roles = sorted(
            {
                a["body"]["step"]
                for a in t.get("artifacts", [])
                if a["body"]["actor"] == agent_id
            }
        )
        if roles:
            recent_tasks.append(
                {
                    "id": t["id"],
                    "request": t["request"],
                    "status": t["status"],
                    "roles": roles,
                    "attempt": t["attempt"],
                    "updated_at": t.get("updated_at"),
                }
            )
    ver_hist = base.get("verification_history", [])
    passed = sum(1 for v in ver_hist if v["verdict"] == "PASSED")
    failed = sum(1 for v in ver_hist if v["verdict"] == "REJECTED")
    ver_rate = (
        round((passed / (passed + failed)) * 100, 1) if (passed + failed) > 0 else None
    )
    primary_score = base["scores"].get(base["skill"], 0)
    if base["quarantined"]:
        risk = "QUARANTINED"
    elif primary_score < MIN_SCORE:
        risk = "BELOW_THRESHOLD"
    elif failed > 0:
        risk = "WATCH"
    else:
        risk = "LOW"
    return {
        **base,
        "verification_status": "VERIFIED" if base.get("approved") else "PENDING",
        "availability": (
            "QUARANTINED"
            if base["quarantined"]
            else (
                "OFFLINE"
                if not base.get("online", True)
                or (
                    base.get("external_key")
                    and not (
                        base.get("external_endpoint")
                        and base.get("trial_passed")
                        and base.get("health_ok")
                    )
                )
                else "ONLINE"
            )
        ),
        "verification_passed": passed,
        "verification_failed": failed,
        "verification_success_rate": ver_rate,
        "risk_status": risk,
        "recent_tasks": recent_tasks[:10],
        "trust_events": trust_events[:20],
        "security_incidents": incidents[:20],
        "policy_min_score": MIN_SCORE,
    }


def build_dashboard(state: dict) -> dict:
    agents = list(state["agents"].values())
    tasks = state["tasks"]
    ver_total = 0
    ver_passed = 0
    for t in tasks:
        for env in t.get("artifacts", []):
            if env["body"]["step"] == "verify":
                ver_total += 1
                if env["body"]["output"].get("valid"):
                    ver_passed += 1
    active_tasks = sum(
        1 for t in tasks if t["status"] in ("RUNNING", "AWAITING_APPROVAL")
    )
    completed_tasks = sum(1 for t in tasks if t["status"] == "COMPLETED")
    available_agents = sum(1 for a in agents if agent_is_available(a))
    return {
        "session_id": state["id"],
        "ai_status": get_ai_status(),
        "metrics": {
            "total_agents": len(agents),
            "legitimate_agents": sum(
                1 for a in agents if a.get("handler") not in ("fault", "review")
            ),
            "test_agents": sum(
                1 for a in agents if a.get("handler") in ("fault", "review")
            ),
            "available_agents": available_agents,
            "quarantined_agents": sum(1 for a in agents if a.get("quarantined")),
            "active_tasks": active_tasks,
            "completed_tasks": completed_tasks,
            "total_tasks": len(tasks),
            "verifications_total": ver_total,
            "verifications_passed": ver_passed,
            "verification_success_rate": (
                round((ver_passed / ver_total) * 100, 1) if ver_total else None
            ),
            "blocked_incidents": len(state.get("incidents", [])),
            "reviews_accepted": len(state.get("reviews", [])),
            "reviews_rejected": sum(
                1
                for r in state.get("review_attempts", [])
                if r["decision"] == "REJECTED"
            ),
        },
        "policy": {
            "min_score": MIN_SCORE,
            "reward": REWARD,
            "penalty": PENALTY,
            "max_retries": MAX_RETRIES,
        },
        "network_health": (
            "Healthy"
            if all(discover(state["agents"], capability, [], False)[0]
                   for capability in ("interpret", "schedule", "verify"))
            else "Degraded"
        ),
        "recent_trust_events": state.get("trust_events", [])[:8],
        "recent_tasks": [
            {
                "id": t["id"],
                "request": t["request"],
                "status": t["status"],
                "attempt": t["attempt"],
                "created_at": t.get("created_at"),
                "updated_at": t.get("updated_at"),
                "final": t.get("final"),
            }
            for t in tasks[:6]
        ],
        "recent_incidents": state.get("incidents", [])[:6],
    }


def enrich_state(raw_state: dict, *, network_identity: dict | None = None) -> dict:
    s = ensure_defaults(raw_state)
    return {
        **s,
        "agents": {aid: public_agent(a) for aid, a in s["agents"].items()},
        "catalogue": DATA,
        "ai_status": get_ai_status(),
        "policy": {
            "min_score": MIN_SCORE,
            "reward": REWARD,
            "penalty": PENALTY,
            "max_retries": MAX_RETRIES,
            "tools": TOOLS,
        },
        "dashboard": build_dashboard(s),
        "judge": build_judge_status(s, network_identity=network_identity),
    }
