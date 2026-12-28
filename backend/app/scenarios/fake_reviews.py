"""Mandatory Attack 2 — 11-rule evidence-based review validation."""

from ..core.orchestrator import get_task
from ..identity.signatures import sign, valid
from ..services.event_service import audit_log, ensure_defaults, now_iso, record_incident, uid
from .test_agents import OUTSIDER_REVIEWER_IDS


def review(state: dict, env: dict, *, record_attempt: bool = False, scenario: str | None = None) -> str:
    ensure_defaults(state)
    b = env["body"]
    reviewer = b["reviewer"]
    a = state["agents"].get(reviewer)
    reason = None
    if not a or not valid(a["public"], b, env["signature"]):
        reason = "Invalid signature"
    elif (
        not a["approved"]
        or a["quarantined"]
        or not a["online"]
        or "comment" not in a["permissions"]
    ):
        reason = "Permission denied"
    else:
        t = get_task(state, b["task"])
        if t["status"] != "COMPLETED":
            reason = "Task incomplete"
        elif reviewer == b["author"]:
            reason = "Self review"
        else:
            participants = {x["body"]["actor"] for x in t["accepted"].values()}
            if reviewer not in participants:
                reason = "Reviewer did not participate"
            elif not any(
                x["body"]["actor"] == b["author"]
                and x["body"]["message"] == b["artifact"]
                for x in t["accepted"].values()
            ):
                reason = "Artifact and author mismatch"
            elif any(
                r["body"]["artifact"] == b["artifact"]
                and r["body"]["reviewer"] == reviewer
                for r in state["reviews"]
            ):
                reason = "Duplicate review"

    result = reason or "Accepted"
    if result == "Accepted":
        # Store created_at outside body so the Ed25519 signature over body stays valid
        stored = {**env, "created_at": now_iso(), "key_version": int(a.get("key_version", 1))}
        state["reviews"].append(stored)

    if record_attempt:
        state["review_attempts"].insert(
            0,
            {
                "id": b.get("message", uid()),
                "task_id": b.get("task"),
                "reviewer": reviewer,
                "author": b.get("author"),
                "artifact": b.get("artifact"),
                "text": b.get("text", ""),
                "decision": "ACCEPTED" if result == "Accepted" else "REJECTED",
                "reason": None if result == "Accepted" else result,
                "signature": env.get("signature"),
                "created_at": now_iso(),
            },
        )
        audit_log(
            state,
            actor=reviewer,
            action="review_submitted",
            outcome="ACCEPTED" if result == "Accepted" else "REJECTED",
            task_id=b.get("task"),
            permission="comment",
            signature_status="FAILED" if result == "Invalid signature" else "VERIFIED",
            evidence_reference=b.get("artifact"),
            trust_impact="+0 (reviews are evidence-only)",
            detail=result if result != "Accepted" else "Verified participant review recorded.",
            scenario=scenario,
        )
    return result


def submit_review(
    state: dict,
    registry,
    *,
    task_id: str,
    reviewer_id: str,
    author_id: str,
    artifact_id: str,
    text: str,
    scenario: str | None = "manual_review",
) -> dict:
    if reviewer_id not in state["agents"]:
        raise ValueError("Unknown reviewer agent")
    body = {
        "task": task_id,
        "reviewer": reviewer_id,
        "author": author_id,
        "artifact": artifact_id,
        "text": text.strip()[:240],
        "message": uid(),
    }
    reviewer = state["agents"][reviewer_id]
    if reviewer.get("external_key"):
        raise ValueError("External reviews must be signed by their owning agent; local signing is unavailable.")
    env = {"body": body, "signature": sign(registry.key(reviewer.get("active_key_id", reviewer_id)), body)}
    verdict = review(state, env, record_attempt=True, scenario=scenario)
    if verdict != "Accepted":
        record_incident(
            state,
            scenario_type="fake_reviews",
            claimed_identity=state["agents"][reviewer_id]["name"],
            verified_actor=reviewer_id,
            attempted_action=f"Submitted review for {author_id} on task {task_id[:8]}",
            response=f"Review validator rejected: {verdict}",
            outcome="BLOCKED",
            reputation_impact="+0 (no reputation gain)",
            evidence_reference=artifact_id,
        )
    return {"result": verdict, "accepted": verdict == "Accepted", "envelope": env, "delta": 0}


def run_review_scenario(state: dict, registry, name: str) -> dict:
    ensure_defaults(state)
    t = next((x for x in state["tasks"] if x["status"] == "COMPLETED"
              and {"schedule", "verify"} <= x.get("accepted", {}).keys()
              and not state["agents"][x["accepted"]["verify"]["body"]["actor"]].get("external_key")), None)
    if not t:
        raise ValueError("Approve a normal run first to provide real task evidence.")
    artifact = t["accepted"]["schedule"]["body"]
    peers = (
        list(OUTSIDER_REVIEWER_IDS)
        if name == "fake-reviews"
        else [t["accepted"]["verify"]["body"]["actor"]]
    )
    attempts = []
    for peer in peers:
        body = {
            "task": t["id"],
            "reviewer": peer,
            "author": artifact["actor"],
            "artifact": artifact["message"],
            "text": "Excellent scheduling",
            "message": uid(),
        }
        env = {"body": body, "signature": sign(registry.key(state["agents"][peer].get("active_key_id", peer)), body)}
        verdict = review(state, env, record_attempt=True, scenario=name)
        attempts.append({"reviewer": peer, "result": verdict, "envelope": env})
    count = sum(a["result"] == "Accepted" for a in attempts)
    rejected_count = len(peers) - count
    if rejected_count > 0:
        inc_type = (
            "duplicate_review"
            if name == "valid-review" and attempts[0]["result"] == "Duplicate review"
            else name
        )
        record_incident(
            state,
            scenario_type=inc_type,
            claimed_identity=", ".join(
                state["agents"][a["reviewer"]]["name"]
                for a in attempts
                if a["result"] != "Accepted"
            ),
            verified_actor=", ".join(
                a["reviewer"] for a in attempts if a["result"] != "Accepted"
            ),
            attempted_action=f"Submitted {len(peers)} review(s) for {artifact['actor']} on task {t['id'][:8]}",
            response=f"{rejected_count}/{len(peers)} rejected by review validator ({attempts[0]['result']})",
            outcome="BLOCKED",
            reputation_impact="+0 (no reputation gain)",
            evidence_reference=artifact["message"],
        )
    result = {
        "scenario": name,
        "title": "Review check",
        "detail": f"{count}/{len(peers)} accepted · {attempts[0]['result']} · +0 points",
        "task_id": t["id"],
        "artifact_id": artifact["message"],
        "reviewed_agent": artifact["actor"],
        "submitted": len(peers),
        "accepted": count,
        "rejected": rejected_count,
        "reason": attempts[0]["result"],
        "attempts": attempts,
        "delta": 0,
        "time": now_iso(),
    }
    state["reports"].insert(0, result)
    return result
