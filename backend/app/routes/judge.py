"""Guided Judge Mode status and persisted interaction checkpoints."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..services.event_service import audit_log, ensure_defaults, now_iso
from ..services.judge_service import build_judge_status

router = APIRouter(prefix="/api/v1/judge", tags=["judge mode"])


class JudgeInspectInput(BaseModel):
    agent_id: str = Field(min_length=1, max_length=64)


@router.get("")
async def v1_judge_status(request: Request):
    db = request.app.state.db
    return build_judge_status(db.read(), network_identity=db.registry.keys.network_identity())


@router.post("/inspect")
async def v1_judge_inspect(request: Request, body: JudgeInspectInput):
    db = request.app.state.db
    with db.edit() as s:
        ensure_defaults(s)
        agent = s["agents"].get(body.agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Unknown agent")
        inspected = s["judge"]["inspected_agents"]
        if body.agent_id not in inspected:
            inspected.append(body.agent_id)
            audit_log(
                s,
                actor="human_operator",
                action="judge_inspect_passport",
                outcome="INSPECTED",
                evidence_reference=agent["fingerprint"],
                detail=f"Inspected Trust Passport for {agent['name']} ({body.agent_id}).",
            )
        return build_judge_status(s, network_identity=db.registry.keys.network_identity())


@router.post("/evidence-export")
async def v1_judge_evidence_export(request: Request):
    db = request.app.state.db
    with db.edit() as s:
        ensure_defaults(s)
        ts = now_iso()
        s["judge"]["evidence_exports"].append(
            {
                "exported_at": ts,
                "session_id": s["id"],
                "format": "signed_evidence_bundle",
            }
        )
        audit_log(
            s,
            actor="human_operator",
            action="evidence_exported",
            outcome="EXPORTED",
            evidence_reference=f"relay-evidence-{s['id'][:8]}.json",
            detail="Downloaded Ed25519-signed evidence bundle (private keys excluded).",
        )
        return build_judge_status(s, network_identity=db.registry.keys.network_identity())
