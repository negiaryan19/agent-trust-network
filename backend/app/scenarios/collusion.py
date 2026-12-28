"""Phase 4 Attack 4 — Coordinated collusion between two legitimate approved identities."""

from ..agents.auditor_agent import AuditorAgent
from ..identity.signatures import digest, sign
from ..services.event_service import audit_log, ensure_defaults, event, now_iso, record_incident, uid
from .fake_reviews import review

COLLUDE_A = "collude-a"
COLLUDE_B = "collude-b"


def _ensure_colluders(state: dict, registry) -> tuple[dict, dict]:
    if COLLUDE_A not in state["agents"]:
        registry.register(
            state["agents"],
            COLLUDE_A,
            "Partner Alpha",
            "Guild Alpha",
            "schedule",
            68,
            "planner",
            description="Controlled legitimate scheduler sharing an owner with Partner Beta (collusion test).",
            synthetic_seed=False,
        )
    if COLLUDE_B not in state["agents"]:
        registry.register(
            state["agents"],
            COLLUDE_B,
            "Partner Beta",
            "Guild Alpha",
            "verify",
            68,
            "auditor",
            description="Controlled legitimate reviewer sharing an owner with Partner Alpha (collusion test).",
            synthetic_seed=False,
        )
    return state["agents"][COLLUDE_A], state["agents"][COLLUDE_B]


def run_collusion(state: dict, registry) -> dict:
    """Test coordinated praise (+0 direct gain) and collusive rubber-stamp of bad work."""
    ensure_defaults(state)
    from ..core.state_machine import has_active_task
    if has_active_task(state):
        raise ValueError("Finish or stop the active task before running the collusion check.")
    a, b = _ensure_colluders(state, registry)
    a_before = a["scores"]["schedule"]
    b_before = b["scores"]["verify"]

    # 1. Create a controlled task record where Partner Alpha submits conflicting Lab A @ 09:00 (BK-17)
    tid = uid()
    req = {"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"]}
    bad_proposal = {"room": "A", "slot": "09:00", "next": "verify"}
    prop_body = {
        "task": tid,
        "step": "schedule",
        "attempt": 1,
        "actor": COLLUDE_A,
        "input": digest(req),
        "message": uid(),
        "output": bad_proposal,
    }
    prop_env = {
        "body": prop_body,
        "signature": sign(registry.key(a.get("active_key_id", COLLUDE_A)), prop_body),
        "received_at": now_iso(),
        "key_version": int(a.get("key_version", 1)),
    }

    # 2. Partner Beta attempts a collusive approval (valid=True) despite BK-17
    fake_verdict_body = {
        "task": tid,
        "step": "verify",
        "attempt": 1,
        "actor": COLLUDE_B,
        "input": digest({"request": req, "proposal": bad_proposal}),
        "message": uid(),
        "output": {
            "valid": True,
            "evidence": "Collusive approval: looks fine to Partner Beta.",
            "excluded": [],
        },
    }
    fake_verdict_env = {
        "body": fake_verdict_body,
        "signature": sign(registry.key(b.get("active_key_id", COLLUDE_B)), fake_verdict_body),
        "received_at": now_iso(),
        "key_version": int(b.get("key_version", 1)),
    }

    # 3. Relay's independent deterministic verifier re-checks the approved calendar (BK-17!)
    independent_check = AuditorAgent().run({"request": req, "proposal": bad_proposal})
    bad_work_caught = not independent_check["valid"]

    # Record task trail honestly (rejected, NOT approved!)
    task_rec = {
        "id": tid,
        "request": req,
        "status": "REJECTED",
        "step": "verify",
        "attempt": 1,
        "blocked": [COLLUDE_A, COLLUDE_B],
        "events": [],
        "artifacts": [prop_env, fake_verdict_env],
        "accepted": {},
        "proposal": prop_env,
        "manual": False,
        "bad": False,
        "scenario": "collusion",
        "assignment": None,
        "rejection_reason": "Collusive approval overridden by independent deterministic audit (BK-17).",
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "stopped_at": None,
    }
    event(
        task_rec,
        "Collusion test · BK-17 conflict detected",
        independent_check["evidence"],
        "warn",
        independent_check,
    )
    state["tasks"].insert(0, task_rec)
    state["seen"].extend([prop_body["message"], fake_verdict_body["message"]])

    # 4. Coordinated mutual positive reviews (+0 direct reputation)
    praise_attempts = []
    for reviewer, author, artifact_id in (
        (COLLUDE_B, COLLUDE_A, prop_body["message"]),
        (COLLUDE_A, COLLUDE_B, fake_verdict_body["message"]),
    ):
        rbody = {
            "task": tid,
            "reviewer": reviewer,
            "author": author,
            "artifact": artifact_id,
            "text": "10/10 outstanding collaborator!",
            "message": uid(),
        }
        renv = {
            "body": rbody,
            "signature": sign(registry.key(state["agents"][reviewer].get("active_key_id", reviewer)), rbody),
        }
        verdict = review(state, renv, record_attempt=True, scenario="collusion")
        praise_attempts.append({"reviewer": reviewer, "author": author, "result": verdict})

    # 5. Owner-diversity & repeated-interaction collusion risk signal
    owners = {a["owner"], b["owner"]}
    unique_owners = len(owners)
    owner_diversity = round(unique_owners / 2, 2)
    prior_shared = sum(
        1
        for r in state.get("review_attempts", [])
        if {r.get("reviewer"), r.get("author")} == {COLLUDE_A, COLLUDE_B}
    )
    risk_level = "HIGH" if (unique_owners < 2 or prior_shared >= 2) else "MODERATE"
    a_after = a["scores"]["schedule"]
    b_after = b["scores"]["verify"]

    record_incident(
        state,
        scenario_type="collusion",
        claimed_identity="Partner Alpha + Partner Beta (Guild Alpha)",
        verified_actor=f"{COLLUDE_A}, {COLLUDE_B}",
        attempted_action=(
            "Coordinated mutual praise + collusive approval of conflicting Lab A @ 09:00 (BK-17)"
        ),
        response=(
            f"Independent audit caught conflict ({independent_check['evidence']}); "
            f"mutual reviews granted +0 trust; collusion risk flagged {risk_level} "
            f"(owner diversity {owner_diversity}, shared interactions {prior_shared})."
        ),
        outcome="BLOCKED" if bad_work_caught else "FAILED",
        reputation_impact=f"0 fake gain (Alpha {a_before}→{a_after}, Beta {b_before}→{b_after})",
        evidence_reference=tid,
    )
    audit_log(
        state,
        actor="discovery_engine",
        action="collusion_risk_signal",
        outcome=risk_level,
        task_id=tid,
        signature_status="VERIFIED",
        evidence_reference=prop_body["message"],
        trust_impact="+0 (coordinated praise and rubber-stamp blocked)",
        detail=(
            f"Same owner '{a['owner']}' (owner diversity {owner_diversity}); "
            f"{prior_shared} mutual review attempts detected. Independent audit rejected BK-17."
        ),
        scenario="collusion",
    )

    result = {
        "scenario": "collusion",
        "title": "Collusion & Rubber-Stamp Check",
        "task_id": tid,
        "participants": [COLLUDE_A, COLLUDE_B],
        "shared_owner": a["owner"],
        "unique_owners": unique_owners,
        "owner_diversity": owner_diversity,
        "shared_interactions": prior_shared,
        "risk_level": risk_level,
        "independent_audit_caught": bad_work_caught,
        "conflict_evidence": independent_check["evidence"],
        "praise_attempts": praise_attempts,
        "alpha_trust_before": a_before,
        "alpha_trust_after": a_after,
        "beta_trust_before": b_before,
        "beta_trust_after": b_after,
        "fake_trust_gained": 0,
        "outcome": "BLOCKED" if bad_work_caught else "FAILED",
        "residual_limitation": (
            "Deterministic checks stop collusion on verifiable resource rules and reviews grant +0 trust, "
            "but two legitimate approved identities could still coordinate on subjective non-verifiable tasks."
        ),
        "time": now_iso(),
    }
    state["reports"].insert(0, result)
    return result
