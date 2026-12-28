"""Human-in-the-loop approval, rejection, and Stop endpoints."""

from fastapi import APIRouter, Request

from ..core.orchestrator import decide, get_task
from ..schemas.tasks import Decision, OptionalReason, RejectBody
from .tasks import _task_or_404

router = APIRouter(tags=["approvals"])


@router.post("/api/v1/tasks/{tid}/stop")
async def v1_task_stop(request: Request, tid: str, body: OptionalReason | None = None):
    with request.app.state.db.edit() as s:
        t = _task_or_404(s, tid)
        decide(s, t, "stop", (body.reason if body else "") or "Stopped by operator")
        return t


@router.post("/api/v1/tasks/{tid}/approve")
async def v1_task_approve(request: Request, tid: str, body: OptionalReason | None = None):
    with request.app.state.db.edit() as s:
        t = _task_or_404(s, tid)
        decide(s, t, "approve", (body.reason if body else "") or "Approved by operator")
        return t


@router.post("/api/v1/tasks/{tid}/reject")
async def v1_task_reject(request: Request, tid: str, body: RejectBody):
    with request.app.state.db.edit() as s:
        t = _task_or_404(s, tid)
        decide(s, t, "reject", body.reason)
        return t


@router.post("/api/tasks/{tid}/decision", include_in_schema=False)
async def legacy_decision(request: Request, tid: str, req: Decision):
    with request.app.state.db.edit() as s:
        t = get_task(s, tid)
        decide(s, t, req.action, req.reason)
        return t
