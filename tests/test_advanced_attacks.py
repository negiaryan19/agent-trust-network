"""Phase 4 tests: Attack 4 (collusion), Attack 5 (late cheat + key rotation), and offline proof."""

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.core.verification import check_envelope
from backend.app.identity.signatures import digest, sign
from backend.app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify_evidence.py"


def test_attack_4_collusion_blocked_and_zero_fake_gain(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        res = client.post("/api/v1/scenarios/collusion")
        assert res.status_code == 200
        rep = res.json()
        assert rep["outcome"] == "BLOCKED"
        assert rep["independent_audit_caught"] is True
        assert rep["owner_diversity"] == 0.5
        assert rep["unique_owners"] == 1
        assert rep["risk_level"] == "HIGH"
        assert rep["fake_trust_gained"] == 0
        assert rep["alpha_trust_before"] == rep["alpha_trust_after"]
        assert rep["beta_trust_before"] == rep["beta_trust_after"]
        assert "subjective" in rep["residual_limitation"].lower()

        incs = client.get("/api/v1/incidents").json()["incidents"]
        assert any(i["scenario_type"] == "collusion" and i["outcome"] == "BLOCKED" for i in incs)
        judge = client.get("/api/v1/judge").json()
        assert judge["advanced_attacks"]["contained"] == 1


def test_attack_5_late_cheat_probation_isolation_recovery_and_key_revocation(tmp_path):
    app = create_app(tmp_path, 0, auth_required=False)
    with TestClient(app) as client:
        baseline = client.post("/api/v1/scenarios/late-cheat")
        assert baseline.status_code == 200
        good_tid = baseline.json()["good_task_id"]
        assert baseline.json()["stage"] == "baseline"
        assert client.get(f"/api/v1/tasks/{good_tid}").json()["status"] == "AWAITING_APPROVAL"
        assert client.get("/api/v1/trust-events").json()["count"] == 0
        assert client.get("/api/v1/judge").json()["scorecard"]["human_decisions"] == 0
        assert client.post("/api/v1/scenarios/late-cheat").status_code == 409
        client.post(f"/api/v1/tasks/{good_tid}/approve", json={"reason": "Inspected baseline"}).raise_for_status()
        res = client.post("/api/v1/scenarios/late-cheat")
        assert res.status_code == 200
        rep = res.json()
        assert rep["outcome"] == "CONTAINED"
        assert rep["schedule_initial"] == 80
        assert rep["schedule_after_good"] == 85
        assert rep["schedule_after_cheat"] == 55
        # Unrelated capability score MUST remain untouched!
        assert rep["review_initial"] == 60
        assert rep["review_after"] == 60
        assert "schedule" in rep["probation_capabilities"]
        assert "review" not in rep["probation_capabilities"]
        assert rep["recovered_by"] == "planner"
        assert rep["recovered_room"] == "B"
        assert rep["recovered_slot"] == "09:00"
        assert rep["old_key_version"] == 1
        assert rep["new_key_version"] == 2
        assert "Revoked credential" in rep["revoked_key_rejection"]
        recovery = client.get(f"/api/v1/tasks/{rep['cheat_task_id']}").json()
        assert recovery["status"] == "AWAITING_APPROVAL"
        assert "final" not in recovery
        client.post(f"/api/v1/tasks/{rep['cheat_task_id']}/approve", json={"reason": "Inspected recovery"}).raise_for_status()

        # Cannot re-run without fresh session
        assert client.post("/api/v1/scenarios/late-cheat").status_code == 409

        judge = client.get("/api/v1/judge").json()
        assert judge["advanced_attacks"]["contained"] == 1
        assert judge["completed_count"] == 0
        assert judge["scorecard"]["fake_trust_gained"] == 0
        assert judge["scorecard"]["successful_recoveries"] >= 1

        # Discovery excludes shift-sched from schedule due to probation + below threshold
        disc = client.post(
            "/api/v1/discovery/search",
            json={"required_capability": "schedule", "minimum_reputation": 50},
        ).json()
        row = next(r for r in disc["candidates"] if r["id"] == "shift-sched")
        assert row["status"] == "excluded"
        assert any("probation" in reason for reason in row["reasons"])

        # Evidence bundle containing rotated agent & pre-rotation artifacts MUST still pass offline verifier!
        fp = client.get("/api/v1/network-identity").json()["fingerprint"]
        bundle = client.get("/api/v1/export").json()
        out = tmp_path / "rotated-bundle.json"
        out.write_text(json.dumps(bundle), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(VERIFIER), str(out), "--expected-fingerprint", fp],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "PASS: 10/10" in proc.stdout


def test_manual_operator_key_rotation_rejects_old_key(tmp_path):
    app = create_app(tmp_path, 0, auth_required=False)
    with TestClient(app) as client:
        old_key = app.state.db.registry.key("planner")
        rot = client.post("/api/v1/agents/planner/rotate-key")
        assert rot.status_code == 200
        data = rot.json()
        assert data["agent"]["key_version"] == 2
        assert len(data["agent"]["revoked_keys"]) == 1

        state = app.state.db.read()
        expected = {
            "task": "t-rot",
            "step": "schedule",
            "attempt": 1,
            "actor": "planner",
            "input": digest({"a": 1}),
            "message": "m-rot",
        }
        body = {**expected, "output": {"room": "B", "slot": "09:00", "next": "verify"}}
        old_env = {"body": body, "signature": sign(old_key, body)}
        assert "Revoked credential" in (check_envelope(state, expected, old_env) or "")
