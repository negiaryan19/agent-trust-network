"""Agent registration, Trust Passport, history, and quarantine endpoints."""

import asyncio

from fastapi import APIRouter, HTTPException, Query, Request

from ..core.orchestrator import toggle
from ..core.policy import CAPABILITIES, MIN_SCORE, TOOLS
from ..identity.authorization import public_agent
from ..identity.external_client import (
    ExternalAgentError,
    check_external_health,
    run_capability_trial,
    validate_endpoint_url,
)
from ..schemas.agents import ChallengeInput, EnrolInput, Status, Worker
from ..services.event_service import audit_log, now_iso, record_incident, uid
from ..services.evidence_store import agent_is_available, build_passport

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
    s = request.state.db.read()
    items = []
    needle = q.strip().lower() if q else ""
    for aid in s["agents"]:
        p = build_passport(s, aid)
        if capability and capability not in (p.get("capabilities") or [p["skill"]]):
            continue
        if available is not None:
            if agent_is_available(p) != available:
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
    return register_local_agent(request.state.db, w)


@router.post("/api/agents/register", include_in_schema=False)
async def legacy_register(request: Request, w: Worker):
    return register_local_agent(request.state.db, w)


@router.post("/api/v1/agents/challenge")
async def v1_challenge(request: Request, inp: ChallengeInput):
    if getattr(request.state, "guest_id", None) and inp.endpoint_url:
        raise HTTPException(status_code=403, detail="External callbacks require an operator session. Guests can use local demo agents.")
    db = request.state.db
    s = db.read()
    if inp.id in s["agents"]:
        raise ValueError("ID already bound")
    endpoint_url = None
    if inp.endpoint_url:
        try:
            endpoint_url = validate_endpoint_url(inp.endpoint_url)
        except ExternalAgentError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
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
        "endpoint": endpoint_url or ("external://" + inp.id),
        "external_endpoint": endpoint_url,
        "transport": "http_external" if endpoint_url else "external_unconnected",
        "trial_passed": False,
        "health_ok": False,
        "health_checked_at": None,
        "trial_evidence": None,
        "external_unavailable_reason": None,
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
    db = request.state.db
    with db.edit() as s:
        if not isinstance(inp.proof, dict) or not isinstance(inp.proof.get("profile"), dict):
            raise ValueError("Malformed enrolment proof")
        profile = inp.proof["profile"]
        if profile.get("skill") not in CAPABILITIES:
            raise ValueError("Unsupported capability")
        if profile.get("external_endpoint"):
            try:
                validate_endpoint_url(profile["external_endpoint"])
            except ExternalAgentError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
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
    return build_passport(request.state.db.read(), agent_id)


@router.get("/api/v1/agents/{agent_id}/trust")
async def v1_agent_trust(request: Request, agent_id: str):
    p = build_passport(request.state.db.read(), agent_id)
    return {
        "agent_id": agent_id,
        "name": p["name"],
        "scores": p["scores"],
        "min_threshold": MIN_SCORE,
        "events": p["trust_events"],
    }


@router.get("/api/v1/agents/{agent_id}/history")
async def v1_agent_history(request: Request, agent_id: str):
    s = request.state.db.read()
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


@router.post("/api/v1/agents/{agent_id}/trial")
async def v1_agent_trial(request: Request, agent_id: str):
    if getattr(request.state, "guest_id", None):
        raise HTTPException(status_code=403, detail="External callbacks require an operator session.")
    db = request.state.db
    snapshot = db.read()["agents"].get(agent_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Unknown agent")
    if not snapshot.get("external_endpoint"):
        raise HTTPException(
            status_code=409,
            detail="Agent has no external HTTP endpoint connected.",
        )
    if not snapshot.get("approved"):
        raise HTTPException(
            status_code=409,
            detail="Agent owner approval is required before capability trial.",
        )
    try:
        evidence = await asyncio.to_thread(run_capability_trial, dict(snapshot))
    except ExternalAgentError as exc:
        with db.edit() as s:
            a = s["agents"].get(agent_id)
            if a:
                a["trial_passed"] = False
                a["health_ok"] = False
                a["health_checked_at"] = now_iso()
                a["external_unavailable_reason"] = str(exc)
                a.setdefault("security_events", []).append(
                    {
                        "type": "trial_failed",
                        "detail": str(exc),
                        "code": exc.code,
                        "time": now_iso(),
                    }
                )
                record_incident(
                    s,
                    scenario_type="external_trial_failed",
                    claimed_identity=a["name"],
                    verified_actor=agent_id,
                    attempted_action=f"External capability trial ({a['skill']})",
                    response=f"Trial rejected ({exc.code}): {exc}",
                    outcome="BLOCKED",
                    reputation_impact="0 (remains excluded from discovery)",
                    evidence_reference=agent_id,
                )
                audit_log(
                    s,
                    actor=agent_id,
                    action="external_trial_failed",
                    outcome="FAILED",
                    signature_status="FAILED" if exc.code == "invalid_signature" else "CHECKED",
                    evidence_reference=agent_id,
                    detail=str(exc),
                )
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    with db.edit() as s:
        a = s["agents"].get(agent_id)
        if not a:
            raise HTTPException(status_code=404, detail="Unknown agent")
        a["trial_passed"] = True
        a["health_ok"] = True
        a["health_checked_at"] = evidence["health"]["checked_at"]
        a["trial_evidence"] = evidence
        a["external_unavailable_reason"] = None
        audit_log(
            s,
            actor=agent_id,
            action="external_trial_passed",
            outcome="PASSED",
            signature_status="VERIFIED",
            evidence_reference=evidence["cases"][0]["message_id"] if evidence["cases"] else agent_id,
            detail=(
                f"External agent passed health check and {len(evidence['cases'])} "
                f"deterministic '{a['skill']}' trial(s); now eligible for discovery."
            ),
        )
        return {"agent": build_passport(s, agent_id), "trial": evidence}


@router.post("/api/v1/agents/{agent_id}/health")
async def v1_agent_health(request: Request, agent_id: str):
    if getattr(request.state, "guest_id", None):
        raise HTTPException(status_code=403, detail="External callbacks require an operator session.")
    db = request.state.db
    snapshot = db.read()["agents"].get(agent_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Unknown agent")
    if not snapshot.get("external_endpoint"):
        raise HTTPException(
            status_code=409,
            detail="Agent is local or has no external HTTP endpoint configured.",
        )
    try:
        health = await asyncio.to_thread(
            check_external_health,
            snapshot["external_endpoint"],
            expected_agent_id=agent_id,
            expected_capability=snapshot["skill"],
        )
    except ExternalAgentError as exc:
        with db.edit() as s:
            a = s["agents"].get(agent_id)
            if a:
                a["health_ok"] = False
                a["health_checked_at"] = now_iso()
                a["external_unavailable_reason"] = str(exc)
                audit_log(
                    s,
                    actor=agent_id,
                    action="external_health_check",
                    outcome="UNAVAILABLE",
                    evidence_reference=agent_id,
                    detail=str(exc),
                )
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    with db.edit() as s:
        a = s["agents"].get(agent_id)
        if not a:
            raise HTTPException(status_code=404, detail="Unknown agent")
        a["health_ok"] = True
        a["health_checked_at"] = health["checked_at"]
        a["external_unavailable_reason"] = None
        audit_log(
            s,
            actor=agent_id,
            action="external_health_check",
            outcome="OK",
            evidence_reference=agent_id,
            detail="External HTTP agent health check passed.",
        )
        return {"agent": build_passport(s, agent_id), "health": health}


@router.post("/api/v1/agents/{agent_id}/rotate-key")
async def v1_rotate_key(request: Request, agent_id: str):
    db = request.state.db
    with db.edit() as s:
        if agent_id not in s["agents"]:
            raise HTTPException(status_code=404, detail="Unknown agent")
        revoked = db.registry.rotate_key(
            s["agents"], agent_id, reason="Operator-initiated key rotation"
        )
        a = s["agents"][agent_id]
        audit_log(
            s,
            actor="human_operator",
            action="key_rotated",
            outcome="ROTATED",
            signature_status="VERIFIED",
            evidence_reference=a["fingerprint"],
            detail=f"Rotated {a['name']} ({agent_id}) from v{revoked['version']} ({revoked['fingerprint']}) to v{a['key_version']} ({a['fingerprint']}).",
        )
        record_incident(
            s,
            scenario_type="key_revocation",
            claimed_identity=f"{a['name']} (key v{revoked['version']})",
            verified_actor="human_operator",
            attempted_action=f"Operator rotated Ed25519 credential for {a['name']}",
            response=f"Archived and revoked key v{revoked['version']} ({revoked['fingerprint']}); active key is now v{a['key_version']}.",
            outcome="CONTAINED",
            reputation_impact="0 (key rotation does not alter reputation)",
            evidence_reference=revoked["fingerprint"],
        )
        return {"agent": build_passport(s, agent_id), "revoked": revoked}


@router.post("/api/v1/agents/{agent_id}/quarantine")
async def v1_quarantine(request: Request, agent_id: str, req: Status | None = None):
    blocked = True if req is None else req.blocked
    with request.state.db.edit() as s:
        if agent_id not in s["agents"]:
            raise HTTPException(status_code=404, detail="Unknown agent")
        toggle(s, agent_id, blocked)
        return build_passport(s, agent_id)


@router.post("/api/v1/agents/{agent_id}/restore")
async def v1_restore(request: Request, agent_id: str):
    with request.state.db.edit() as s:
        if agent_id not in s["agents"]:
            raise HTTPException(status_code=404, detail="Unknown agent")
        toggle(s, agent_id, False)
        return build_passport(s, agent_id)


@router.post("/api/agents/{agent_id}/quarantine", include_in_schema=False)
async def legacy_quarantine(request: Request, agent_id: str, req: Status):
    with request.state.db.edit() as s:
        toggle(s, agent_id, req.blocked)
        return public_agent(s["agents"][agent_id])
