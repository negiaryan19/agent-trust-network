"""Task creation, parsing, inspection, and Step Mode execution endpoints."""

import asyncio

from fastapi import APIRouter, HTTPException, Request

from ..agents.scout_agent import interpret
from ..ai.intent_extractor import extract_request
from ..ai.provider import get_ai_status
from ..core.orchestrator import get_task
from ..schemas.tasks import Job, NaturalJob, ParseInput

router = APIRouter(tags=["tasks"])


def _task_or_404(state: dict, tid: str) -> dict:
    for t in state["tasks"]:
        if t["id"] == tid:
            return t
    raise HTTPException(status_code=404, detail="Unknown task")


@router.post("/api/v1/parse")
async def v1_parse(inp: ParseInput):
    extracted = await asyncio.to_thread(
        extract_request, inp.text, inp.fallback_seats, inp.fallback_allowed
    )
    matched = (
        {
            "status": "NEEDS_CLARIFICATION",
            "reason": extracted["clarification_reason"],
            "all_scores": {},
        }
        if extracted.get("needs_clarification")
        else interpret(
            {
                "text": extracted["text"],
                "seats": extracted["seats"],
                "allowed": extracted["allowed"],
            }
        )
    )
    return {"extracted": extracted, "scout_match": matched, "ai_status": get_ai_status()}


@router.post("/api/v1/tasks")
async def v1_create_task(request: Request, payload: NaturalJob | Job):
    if isinstance(payload, NaturalJob):
        nl = payload
        extracted = await asyncio.to_thread(
            extract_request,
            nl.request,
            nl.seats or 30,
            list(nl.allowed) if nl.allowed else None,
        )
        if extracted.get("day", "Monday").lower() != "monday":
            raise ValueError(
                f"Only Monday slots are available in the synthetic catalogue (received {extracted['day']})."
            )
        if extracted.get("needs_clarification"):
            raise ValueError(
                extracted.get("clarification_reason")
                or "Clarify the requested time slot (09:00, 10:00, or 11:00)."
            )
        job = Job(
            text=extracted["text"],
            seats=nl.seats if nl.seats is not None else extracted["seats"],
            allowed=sorted(nl.allowed) if nl.allowed else extracted["allowed"],
            manual=nl.manual,
        )
        return request.app.state.launch(job, ai_info=extracted, target_db=request.state.db)
    return request.app.state.launch(payload, target_db=request.state.db)


@router.post("/api/tasks", include_in_schema=False)
async def legacy_create_task(request: Request, req: Job):
    return request.app.state.launch(req, target_db=request.state.db)


@router.get("/api/v1/tasks")
async def v1_tasks(request: Request):
    s = request.state.db.read()
    return {"tasks": s["tasks"], "count": len(s["tasks"])}


@router.get("/api/v1/tasks/{tid}")
async def v1_task(request: Request, tid: str):
    return _task_or_404(request.state.db.read(), tid)


@router.get("/api/v1/tasks/{tid}/events")
async def v1_task_events(request: Request, tid: str):
    t = _task_or_404(request.state.db.read(), tid)
    return {"task_id": tid, "status": t["status"], "events": t["events"]}


@router.get("/api/v1/tasks/{tid}/artifacts")
async def v1_task_artifacts(request: Request, tid: str):
    t = _task_or_404(request.state.db.read(), tid)
    return {
        "task_id": tid,
        "artifacts": t.get("artifacts", []),
        "accepted": t.get("accepted", {}),
    }


@router.post("/api/v1/tasks/{tid}/step")
async def v1_task_step(request: Request, tid: str):
    _task_or_404(request.state.db.read(), tid)
    await request.app.state.advance(tid, False, target_db=request.state.db)
    return _task_or_404(request.state.db.read(), tid)


@router.post("/api/tasks/{tid}/step", include_in_schema=False)
async def legacy_task_step(request: Request, tid: str):
    await request.app.state.advance(tid, False, target_db=request.state.db)
    return get_task(request.state.db.read(), tid)
