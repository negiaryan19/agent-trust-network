"""Automatic capability discovery endpoint."""

from fastapi import APIRouter, Request

from ..core.discovery import discover
from ..core.policy import TOOLS
from ..identity.authorization import public_agent
from ..schemas.agents import DiscoveryQuery

router = APIRouter(tags=["discovery"])


@router.post("/api/v1/discovery/search")
async def v1_discovery_search(request: Request, q: DiscoveryQuery):
    s = request.app.state.db.read()
    winner, rows = discover(
        s["agents"],
        q.required_capability,
        q.exclude_ids,
        q.allow_proxy,
        min_score=q.minimum_reputation,
        required_permission=q.required_permission,
    )
    return {
        "required_capability": q.required_capability,
        "required_permission": q.required_permission or TOOLS[q.required_capability],
        "minimum_reputation": q.minimum_reputation,
        "task_id": q.task_id,
        "ranking_rule": "capability trust descending, stable agent ID ascending",
        "selected": winner,
        "selected_agent": public_agent(s["agents"][winner]) if winner else None,
        "candidates": rows,
    }
