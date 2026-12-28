"""System health, dashboard, sessions, audit ledger, incidents, and export endpoints."""

import asyncio
import json

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from ..ai.provider import get_ai_status
from ..auth import SESSION_COOKIE
from ..identity.signatures import digest
from ..services.evidence_store import build_dashboard, enrich_state
from ..services.reporting import build_export_payload
from ..session_manager import GUEST_COOKIE, public_demo_enabled

router = APIRouter(tags=["audit & system"])


@router.get("/api/state", include_in_schema=False)
async def legacy_state(request: Request):
    db = request.state.db
    return enrich_state(db.read(), network_identity=db.registry.keys.network_identity())


@router.post("/api/sessions", include_in_schema=False)
async def legacy_fresh_session(request: Request):
    return {"id": request.state.db.fresh()["id"]}


@router.get("/api/v1/stream")
async def v1_stream(request: Request):
    """Server-Sent Events notification stream for live task, trust, and audit updates."""
    db = request.state.db

    async def event_gen():
        last_sig = ""
        ticks = 0
        while not await request.is_disconnected():
            if getattr(request.state, "guest_id", None):
                authorized = request.app.state.guests.get(request.cookies.get(GUEST_COOKIE)) is not None
            else:
                authorized = request.app.state.auth.is_authenticated(request.cookies.get(SESSION_COOKIE))
            if not authorized:
                yield 'event: session-expired\ndata: {}\n\n'
                return
            state = db.read()
            cur_sig = digest(
                {
                    "id": state["id"],
                    "tasks": [
                        (t["id"], t["status"], t["attempt"], t.get("updated_at"), len(t.get("events", [])))
                        for t in state["tasks"]
                    ],
                    "trust": len(state.get("trust_events", [])),
                    "incidents": len(state.get("incidents", [])),
                    "audit": len(state.get("audit_events", [])),
                    "judge": state.get("judge", {}),
                    "agents": {
                        aid: (a["quarantined"], a.get("health_ok"), a.get("trial_passed"), a.get("key_version"), a["scores"])
                        for aid, a in state["agents"].items()
                    },
                }
            )
            if cur_sig != last_sig:
                last_sig = cur_sig
                payload = json.dumps({"session_id": state["id"], "version": cur_sig[:16]})
                yield f"event: state\ndata: {payload}\n\n"
            elif ticks % 30 == 0:
                yield ": ping\n\n"
            ticks += 1
            await asyncio.sleep(0.4)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/api/v1/health")
async def v1_health(request: Request):
    s = request.state.db.read()
    return {
        "status": "ok",
        "service": "relay",
        "version": "2.0.0",
        "database": "connected",
        "session_id": s["id"],
        "agents": len(s["agents"]),
        "ai_status": get_ai_status(),
        "public_demo_mode": public_demo_enabled(),
        "active_guests": request.app.state.guests.active_count(),
        "synthetic_only": True,
        "shared_process_simulation": True,
    }


@router.get("/api/v1/dashboard")
async def v1_dashboard(request: Request):
    return build_dashboard(request.state.db.read())


@router.get("/api/v1/sessions")
async def v1_list_sessions(request: Request):
    return {"sessions": request.state.db.list_sessions()}


@router.post("/api/v1/sessions")
async def v1_fresh_session(request: Request):
    s = request.state.db.fresh()
    return {"id": s["id"], "created_at": s["created_at"]}


@router.get("/api/v1/audit")
async def v1_audit(
    request: Request,
    task_id: str | None = Query(default=None),
    actor: str | None = Query(default=None),
    action: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    scenario: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
):
    rows = request.state.db.read().get("audit_events", [])
    if task_id:
        rows = [r for r in rows if r.get("task_id") == task_id]
    if actor:
        rows = [r for r in rows if r.get("actor") == actor]
    if action:
        rows = [r for r in rows if action.lower() in r.get("action", "").lower()]
    if outcome:
        rows = [r for r in rows if r.get("outcome") == outcome]
    if scenario:
        rows = [r for r in rows if r.get("scenario") == scenario]
    if q:
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle
            in f"{r.get('actor','')} {r.get('action','')} {r.get('detail','')} {r.get('outcome','')}".lower()
        ]
    return {"events": rows, "count": len(rows)}


@router.get("/api/v1/incidents")
async def v1_incidents(request: Request):
    items = request.state.db.read().get("incidents", [])
    return {"incidents": items, "count": len(items)}


@router.get("/api/v1/trust-events")
async def v1_trust_events(
    request: Request, agent_id: str | None = Query(default=None)
):
    items = request.state.db.read().get("trust_events", [])
    if agent_id:
        items = [x for x in items if x["agent_id"] == agent_id]
    return {"events": items, "count": len(items)}


@router.get("/api/v1/network-identity")
async def v1_network_identity(request: Request):
    return request.state.db.registry.keys.network_identity()


@router.get("/api/v1/export")
async def v1_export(request: Request):
    db = request.state.db
    bundle = build_export_payload(db.read(), db.registry)
    sid = bundle["manifest"]["session_id"][:8]
    return JSONResponse(
        bundle,
        headers={
            "Content-Disposition": f'attachment; filename="relay-evidence-{sid}.json"'
        },
    )
