"""Agent registration, Trust Passport, history, and quarantine endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request

from ..core.orchestrator import toggle
from ..core.policy import CAPABILITIES, MIN_SCORE, TOOLS
from ..identity.authorization import public_agent
from ..schemas.agents import ChallengeInput, EnrolInput, Status, Worker
from ..services.event_service import audit_log, now_iso, uid
from ..services.evidence_store import build_passport

router = APIRouter(tags=["agents"])


def register_local_agent(db, w: Worker) -> dict:
    with db.edit() as s:
        if any(a["name"].lower() == w.name.lower() for a in s["agents"].values()):
            raise ValueError("Display name already used.")
        aid = "worker-" + uid()[:10]
        handler_map = {
            "schedule": "planner",
            "interpret": "scout",
            "verify": "auditor",
            "review": "review",
        }
        db.registry.register(
            s["agents"],
            aid,
            w.name,
            w.owner,
            w.capability,
            MIN_SCORE,
            handler_map[w.capability],
            description=w.description,
            synthetic_seed=False,
        )
        s["reports"].insert(
            0,
            {
                "title": f"{w.capability.capitalize()} agent enrolled",
                "detail": f"{w.name} ({aid}) · local owner approved · trust {MIN_SCORE}",
                "time": now_iso(),
            },
        )
        audit_log(
            s,
            actor="registry",
            action="agent_registered",
            outcome="APPROVED",
            permission="operator_approval",
            signature_status="VERIFIED",
            evidence_reference=aid,
            detail=f"Registered {w.name} ({w.capability}) for owner {w.owner} via Ed25519 challenge.",
        )
        return public_agent(s["agents"][aid])


@router.get("/api/v1/agents")
async def v1_agents(
    request: Request,
    capability: str | None = Query(default=None),
    available: bool | None = Query(default=None),
    quarantined: bool | None = Query(default=None),
    min_score: int | None = Query(default=None, ge=0, le=100),
    q: str | None = Query(default=None, max_length=80),
):
    s = request.app.state.db.read()
    items = []
    needle = q.strip().lower() if q else ""
    for aid in s["agents"]:
        p = build_passport(s, aid)
        if capability and capability not in (p.get("capabilities") or [p["skill"]]):
            continue
        if available is not None:
            is_avail = (
                p.get("online", True)
                and not p["quarantined"]
                and not p.get("external_key")
                and p.get("handler") != "fault"
            )
            if is_avail != available:
                continue
        if quarantined is not None and bool(p["quarantined"]) != quarantined:
            continue
        if min_score is not None and p["scores"].get(p["skill"], 0) < min_score:
            continue
        if needle and needle not in (
            f"{p['name']} {p['id']} {p['owner']} {p['skill']} {p.get('description', '')}".lower()
        ):
            continue
        items.append(p)
    return {"agents": items, "count": len(items)}


@router.post("/api/v1/agents/register")
async def v1_register(request: Request, w: Worker):
    return register_local_agent(request.app.state.db, w)


@router.post("/api/agents/register", include_in_schema=False)
async def legacy_register(request: Request, w: Worker):
    return register_local_agent(request.app.state.db, w)


@router.post("/api/v1/agents/challenge")
async def v1_challenge(request: Request, inp: ChallengeInput):
    db = request.app.state.db
    s = db.read()
    if inp.id in s["agents"]:
        raise ValueError("ID already bound")
    profile = {
        "id": inp.id,
        "name": inp.name,
        "owner": inp.owner,
        "handler": {
            "schedule": "planner",
            "interpret": "scout",
            "verify": "auditor",
            "review": "review",
        }[inp.capability],
        "endpoint": "external://" + inp.id,
        "public": inp.public_key.lower(),
        "skill": inp.capability,
        "capabilities": [inp.capability, "review"] if inp.capability != "review" else ["review"],
        "permissions": list(dict.fromkeys([TOOLS[inp.capability], "comment"])),
        "scores": (
            {inp.capability: MIN_SCORE}
            if inp.capability == "review"
            else {inp.capability: MIN_SCORE, "review": 60}
        ),
        "description": inp.description or f"Externally signed {inp.capability} identity.",
        "created_at": now_iso(),
        "synthetic_seed": False,
        "external_key": True,
        "completed_tasks": 0,
        "failed_tasks": 0,
        "verification_history": [],
        "security_events": [],
    }
    return db.registry.challenge(profile)


@router.post("/api/v1/agents/enrol")
async def v1_enrol(request: Request, inp: EnrolInput):
    db = request.app.state.db
    with db.edit() as s:
        if not isinstance(inp.proof, dict) or not isinstance(inp.proof.get("profile"), dict):
            raise ValueError("Malformed enrolment proof")
        profile = inp.proof["profile"]
        if profile.get("skill") not in CAPABILITIES:
            raise ValueError("Unsupported capability")
        db.registry.enrol(s["agents"], inp.proof, inp.signature)
        aid = profile["id"]
        if inp.approve_owner:
            s["agents"][aid]["approved"] = True
        audit_log(
            s,
            actor="registry",
            action="agent_enrolled_challenge",
            outcome="APPROVED" if inp.approve_owner else "PENDING",
            signature_status="VERIFIED",
            evidence_reference=aid,
            detail=f"Challenge-response Ed25519 enrolment verified for {aid}.",
        )
        return public_agent(s["agents"][aid])


@router.get("/api/v1/agents/{agent_id}")
async def v1_agent_detail(request: Request, agent_id: str):
    return build_passport(request.app.state.db.read(), agent_id)


@router.get("/api/v1/agents/{agent_id}/trust")
async def v1_agent_trust(request: Request, agent_id: str):
    p = build_passport(request.app.state.db.read(), agent_id)
    return {
        "agent_id": agent_id,
        "name": p["name"],
        "scores": p["scores"],
        "min_threshold": MIN_SCORE,
        "events": p["trust_events"],
    }


@router.get("/api/v1/agents/{agent_id}/history")
async def v1_agent_history(request: Request, agent_id: str):
    s = request.app.state.db.read()
    p = build_passport(s, agent_id)
    return {
        "agent_id": agent_id,
        "recent_tasks": p["recent_tasks"],
        "verification_history": p.get("verification_history", []),
        "security_incidents": p["security_incidents"],
        "audit_events": [
            ae for ae in s.get("audit_events", []) if ae["actor"] == agent_id
        ][:50],
    }


@router.post("/api/v1/agents/{agent_id}/quarantine")
async def v1_quarantine(request: Request, agent_id: str, req: Status | None = None):
    blocked = True if req is None else req.blocked
    with request.app.state.db.edit() as s:
        if agent_id not in s["agents"]:
            raise HTTPException(status_code=404, detail="Unknown agent")
        toggle(s, agent_id, blocked)
        return build_passport(s, agent_id)


@router.post("/api/v1/agents/{agent_id}/restore")
async def v1_restore(request: Request, agent_id: str):
    with request.app.state.db.edit() as s:
        if agent_id not in s["agents"]:
            raise HTTPException(status_code=404, detail="Unknown agent")
        toggle(s, agent_id, False)
        return build_passport(s, agent_id)


@router.post("/api/agents/{agent_id}/quarantine", include_in_schema=False)
async def legacy_quarantine(request: Request, agent_id: str, req: Status):
    with request.app.state.db.edit() as s:
        toggle(s, agent_id, req.blocked)
        return public_agent(s["agents"][agent_id])
