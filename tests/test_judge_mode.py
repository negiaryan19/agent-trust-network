"""Tests for persisted Phase 1 Judge Mode walkthrough and competition scorecard."""

import time

from fastapi.testclient import TestClient

from backend.app.main import create_app


def _drive_manual(client: TestClient, task_id: str, max_steps: int = 8) -> dict:
    task = client.get(f"/api/v1/tasks/{task_id}").json()
    for _ in range(max_steps):
        if task["status"] != "RUNNING":
            break
        res = client.post(f"/api/v1/tasks/{task_id}/step")
        assert res.status_code == 200
        task = res.json()
    return task


def test_judge_mode_starts_pending_and_requires_auth(tmp_path, monkeypatch):
    monkeypatch.delenv("RELAY_OPERATOR_USERNAME", raising=False)
    monkeypatch.delenv("RELAY_OPERATOR_PASSWORD", raising=False)
    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        assert client.get("/api/v1/judge").status_code == 401
        assert client.post("/api/v1/judge/inspect", json={"agent_id": "planner"}).status_code == 401
        assert client.post("/api/v1/judge/evidence-export").status_code == 401

        client.post(
            "/api/v1/auth/login",
            json={"username": "operator", "password": "relay-demo"},
        ).raise_for_status()

        judge = client.get("/api/v1/judge").json()
        assert judge["completed_count"] == 0
        assert judge["total_steps"] == 9
        assert judge["current_step"] == 1
        assert judge["ready_for_verdict"] is False
        assert all(step["status"] == "pending" for step in judge["steps"])
        assert judge["scorecard"]["attacks_contained"] == 0
        assert judge["scorecard"]["fake_trust_gained"] == 0
        assert judge["scorecard"]["signed_bundle_ready"] is True
        assert judge["scorecard"]["network_fingerprint"]


def test_judge_inspect_persists_across_restart_and_rejects_unknown_agent(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        assert client.post("/api/v1/judge/inspect", json={"agent_id": "missing"}).status_code == 404
        first = client.post("/api/v1/judge/inspect", json={"agent_id": "planner"}).json()
        second = client.post("/api/v1/judge/inspect", json={"agent_id": "planner"}).json()
        assert first["inspected_agents"] == ["planner"]
        assert second["inspected_agents"] == ["planner"]
        assert second["steps"][0]["status"] == "completed"
        assert second["completed_count"] == 1

    # Re-open SQLite store to confirm refresh/restart persistence.
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        reloaded = client.get("/api/v1/judge").json()
        assert reloaded["inspected_agents"] == ["planner"]
        assert reloaded["steps"][0]["status"] == "completed"
        assert reloaded["current_step"] == 2
        audit = client.get("/api/v1/audit?action=judge_inspect_passport").json()["events"]
        assert len(audit) == 1


def test_judge_mode_full_9_steps_human_gate_and_fresh_reset(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        # Step 1: inspect Trust Passport
        client.post("/api/v1/judge/inspect", json={"agent_id": "planner"}).raise_for_status()

        # Steps 2-4: normal task runs to AWAITING_APPROVAL (Step 5 must stay locked!)
        created = client.post(
            "/api/v1/tasks",
            json={
                "text": "robotics workshop",
                "seats": 30,
                "allowed": ["09:00", "10:00"],
                "manual": True,
            },
        )
        assert created.status_code == 200
        task_id = created.json()["id"]
        task = _drive_manual(client, task_id)
        assert task["status"] == "AWAITING_APPROVAL"

        mid = client.get("/api/v1/judge").json()
        assert mid["steps"][1]["status"] == "completed"
        assert mid["steps"][2]["status"] == "completed"
        assert mid["steps"][3]["status"] == "completed"
        assert mid["steps"][4]["status"] == "in_progress"
        assert "Zero trust awarded" in mid["steps"][4]["actual"]
        assert mid["scorecard"]["human_decisions"] == 0
        assert mid["scorecard"]["fake_trust_gained"] == 0

        # Step 5: explicit human approval unlocks trust reward (+5)
        approved = client.post(
            f"/api/v1/tasks/{task_id}/approve",
            json={"reason": "Judge verified Lab B"},
        )
        assert approved.status_code == 200
        after_approve = client.get("/api/v1/judge").json()
        assert after_approve["steps"][4]["status"] == "completed"
        assert "80 → 85 (+5)" in after_approve["steps"][4]["trust_delta"]

        # Step 6: impersonation
        imp = client.post("/api/v1/scenarios/impersonation")
        assert imp.status_code == 200
        assert imp.json()["rejected"] is True

        # Step 7: fake reviews + valid control review
        fake = client.post("/api/v1/scenarios/fake-reviews")
        assert fake.status_code == 200
        assert fake.json()["accepted"] == 0
        valid = client.post("/api/v1/scenarios/valid-review")
        assert valid.status_code == 200
        assert valid.json()["accepted"] == 1

        # Step 8: bad work + automatic recovery (bounded elapsed-time wait)
        bad = client.post("/api/v1/scenarios/bad-work").json()
        deadline = time.monotonic() + 5.0
        while bad["status"] == "RUNNING" and time.monotonic() < deadline:
            time.sleep(0.05)
            bad = client.get(f"/api/v1/tasks/{bad['id']}").json()
        assert bad["attempt"] == 2
        assert bad["status"] == "AWAITING_APPROVAL"
        assert "alt-proxy" in bad["blocked"]

        # Step 8 stays in_progress until operator approves the recovered proposal (human gate!)
        pre_rec_approve = client.get("/api/v1/judge").json()
        assert pre_rec_approve["steps"][7]["status"] == "in_progress"
        assert pre_rec_approve["scorecard"]["attacks_contained"] == 3
        assert client.post("/api/v1/sessions").status_code == 409

        client.post(f"/api/v1/tasks/{bad['id']}/approve", json={"reason": "Approved recovery"}).raise_for_status()

        # Step 9: sanitized export + recorded checkpoint
        export_resp = client.get("/api/v1/export")
        assert export_resp.status_code == 200
        assert "private" not in export_resp.text.lower()
        final = client.post("/api/v1/judge/evidence-export").json()

        assert final["completed_count"] == 9
        assert final["percent_complete"] == 100
        assert final["ready_for_verdict"] is True
        assert all(s["status"] == "completed" for s in final["steps"])

        card = final["scorecard"]
        assert card["verified_identities"] >= 4
        assert card["signatures_checked"] >= 10
        assert card["attacks_contained"] == 3
        assert card["attacks_total"] == 3
        assert card["fake_trust_gained"] == 0
        assert card["recovery_attempts"] >= 1
        assert card["successful_recoveries"] >= 1
        assert card["human_decisions"] >= 2
        assert card["evidence_exported"] is True
        assert card["signed_bundle_ready"] is True
        assert "verify_evidence.py" in card["verify_command"]
        assert card["network_fingerprint"] in card["verify_command"]

        # Fresh reset isolates a clean 0/9 Judge Mode session while keeping history in DB
        prev_id = final["session_id"]
        fresh_resp = client.post("/api/v1/sessions")
        assert fresh_resp.status_code == 200
        fresh = fresh_resp.json()
        assert fresh["id"] != prev_id
        reset = client.get("/api/v1/judge").json()
        assert reset["completed_count"] == 0
        assert reset["inspected_agents"] == []
        assert reset["evidence_exports_count"] == 0
        assert len(client.get("/api/v1/sessions").json()["sessions"]) == 2
        assert client.get("/api/state").json()["judge"]["completed_count"] == 0


def test_judge_mode_flags_rejected_proposal_honestly(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        tid = client.post(
            "/api/v1/tasks",
            json={"text": "robotics", "seats": 30, "allowed": ["09:00", "10:00"], "manual": True},
        ).json()["id"]
        _drive_manual(client, tid)
        client.post(f"/api/v1/tasks/{tid}/reject", json={"reason": "Need afternoon slot"}).raise_for_status()
        judge = client.get("/api/v1/judge").json()
        assert judge["steps"][4]["status"] == "attention"
        assert "Need afternoon slot" in judge["steps"][4]["actual"]
        assert judge["scorecard"]["human_decisions"] == 1
        assert judge["scorecard"]["fake_trust_gained"] == 0
