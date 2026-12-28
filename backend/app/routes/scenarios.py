"""Controlled security attack scenario and review validation endpoints."""

from typing import Literal

from fastapi import APIRouter, Request

from ..scenarios import ensure_proxy_ranks_first, run_scenario, submit_review
from ..schemas.evidence import ReviewInput
from ..schemas.tasks import Job

router = APIRouter(tags=["scenarios"])


def _run_bad_work(request: Request):
    with request.state.db.edit() as s:
        ensure_proxy_ranks_first(s)
    return request.app.state.launch(
        Job(text="robotics workshop", seats=30, allowed=["09:00", "10:00"]),
        bad=True,
        target_db=request.state.db,
    )


@router.post("/api/v1/reviews")
async def v1_submit_review(request: Request, inp: ReviewInput):
    db = request.state.db
    with db.edit() as s:
        return submit_review(
            s,
            db.registry,
            task_id=inp.task_id,
            reviewer_id=inp.reviewer_id,
            author_id=inp.author_id,
            artifact_id=inp.artifact_id,
            text=inp.text,
        )


@router.get("/api/v1/reviews")
async def v1_list_reviews(request: Request):
    s = request.state.db.read()
    return {"accepted": s.get("reviews", []), "attempts": s.get("review_attempts", [])}


@router.post("/api/v1/scenarios/impersonation")
async def v1_impersonation(request: Request):
    db = request.state.db
    with db.edit() as s:
        return run_scenario(s, db.registry, "impersonation")


@router.post("/api/v1/scenarios/fake-reviews")
async def v1_fake_reviews(request: Request):
    db = request.state.db
    with db.edit() as s:
        return run_scenario(s, db.registry, "fake-reviews")


@router.post("/api/v1/scenarios/valid-review")
async def v1_valid_review(request: Request):
    db = request.state.db
    with db.edit() as s:
        return run_scenario(s, db.registry, "valid-review")


@router.post("/api/v1/scenarios/bad-work")
async def v1_bad_work(request: Request):
    return _run_bad_work(request)


@router.post("/api/v1/scenarios/collusion")
async def v1_collusion(request: Request):
    db = request.state.db
    with db.edit() as s:
        return run_scenario(s, db.registry, "collusion")


@router.post("/api/v1/scenarios/late-cheat")
async def v1_late_cheat(request: Request):
    db = request.state.db
    with db.edit() as s:
        return run_scenario(s, db.registry, "late-cheat")


@router.post("/api/scenarios/{name}", include_in_schema=False)
async def legacy_scenario(
    request: Request,
    name: Literal["impersonation", "fake-reviews", "valid-review", "bad-work"],
):
    if name == "bad-work":
        return _run_bad_work(request)
    db = request.state.db
    with db.edit() as s:
        return run_scenario(s, db.registry, name)
