"""Integration regressions found during the final hackathon rehearsal."""

import asyncio
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.app.auth import SESSION_COOKIE
from backend.app.core.orchestrator import dispatch, execute, receive, start
from backend.app.main import create_app
from backend.app.routes.audit import v1_stream
from backend.app.session_manager import GUEST_COOKIE
from scripts.verify_evidence import verify_bundle


def _verified_task(app, *, bad=False):
    db = app.state.db
    with db.edit() as state:
        task = start(state, {"text": "robotics", "seats": 30, "allowed": ["09:00", "10:00"]}, bad=bad, manual=True)
        for _ in range(8):
            if task["status"] != "RUNNING":
                break
            job = dispatch(state, task)
            actor = state["agents"][job[0]["actor"]]
            env = execute(db.registry, job, key_id=actor.get("active_key_id", actor["id"]))
            assert receive(state, task, env)
        assert task["status"] == "AWAITING_APPROVAL"
        return task["id"]


def test_reviews_continue_after_rotation_and_historical_reviews_verify(tmp_path):
    app = create_app(tmp_path, 0, auth_required=False)
    with TestClient(app) as client:
        first = _verified_task(app)
        client.post(f"/api/v1/tasks/{first}/approve").raise_for_status()
        assert client.post("/api/v1/scenarios/valid-review").json()["accepted"] == 1
        client.post("/api/v1/agents/auditor/rotate-key").raise_for_status()
        second = _verified_task(app)
        client.post(f"/api/v1/tasks/{second}/approve").raise_for_status()
        assert client.post("/api/v1/scenarios/valid-review").json()["accepted"] == 1
        assert client.post("/api/v1/scenarios/valid-review").json()["reason"] == "Duplicate review"
        checks = verify_bundle(client.get("/api/v1/export").json())
        assert all(ok for _, ok, _ in checks), checks


def test_rejected_recovery_does_not_complete_judge_step(tmp_path):
    app = create_app(tmp_path, 0, auth_required=False)
    with TestClient(app) as client:
        tid = _verified_task(app, bad=True)
        client.post(f"/api/v1/tasks/{tid}/reject", json={"reason": "Declined recovered proposal"}).raise_for_status()
        step = client.get("/api/v1/judge").json()["steps"][7]
        assert step["status"] == "attention"
        assert "not been approved" in step["actual"]


def test_late_cheat_cannot_continue_after_baseline_rejection(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        baseline = client.post("/api/v1/scenarios/late-cheat").json()
        client.post(f"/api/v1/tasks/{baseline['good_task_id']}/reject", json={"reason": "Rejected baseline"}).raise_for_status()
        assert client.post("/api/v1/scenarios/late-cheat").status_code == 409
        assert client.get("/api/v1/trust-events").json()["count"] == 0


def test_guest_capacity_preserves_existing_visitor(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("RELAY_MAX_GUEST_SESSIONS", "1")
    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        client.post("/api/v1/demo/start").raise_for_status()
        first = client.get("/api/state").json()["id"]
        cookie = client.cookies.get(GUEST_COOKIE)
        assert client.post("/api/v1/demo/start").status_code == 503
        assert client.cookies.get(GUEST_COOKIE) == cookie
        assert client.get("/api/state").json()["id"] == first


def test_guest_cannot_initiate_host_callbacks(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        client.post("/api/v1/demo/start").raise_for_status()
        payload = {"id": "guest-external", "name": "Guest Agent", "owner": "Guest Owner",
                   "capability": "schedule", "public_key": "a" * 64, "endpoint_url": "http://127.0.0.1:9000"}
        assert client.post("/api/v1/agents/challenge", json=payload).status_code == 403
        assert client.post("/api/v1/agents/scout/trial").status_code == 403
        assert client.post("/api/v1/agents/scout/health").status_code == 403


def test_live_stream_stops_after_operator_logout(tmp_path):
    async def run():
        app = create_app(tmp_path, 0, auth_required=True)
        token = app.state.auth.create_session()
        request = SimpleNamespace(app=app, state=SimpleNamespace(db=app.state.db, guest_id=None), cookies={SESSION_COOKIE: token})
        async def connected():
            return False
        request.is_disconnected = connected
        response = await v1_stream(request)
        assert "event: state" in await anext(response.body_iterator)
        app.state.auth.revoke(token)
        assert "event: session-expired" in await anext(response.body_iterator)
        await response.body_iterator.aclose()
    asyncio.run(run())


def test_guest_logout_cancels_worker_and_closes_stream(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    async def run():
        app = create_app(tmp_path, 10, auth_required=True)
        from backend.app.schemas.tasks import Job
        gid, store = app.state.guests.create()
        cookie = app.state.guests.make_cookie(gid)
        app.state.launch(Job(text="robotics", seats=30, allowed=["09:00"], manual=False), target_db=store)
        await asyncio.sleep(0)
        request = SimpleNamespace(app=app, state=SimpleNamespace(db=store, guest_id=gid), cookies={GUEST_COOKIE: cookie})
        async def connected():
            return False
        request.is_disconnected = connected
        response = await v1_stream(request)
        assert "event: state" in await anext(response.body_iterator)
        assert app.state.guests.destroy(cookie)
        assert "event: session-expired" in await anext(response.body_iterator)
        await response.body_iterator.aclose()
        await asyncio.sleep(0)
        assert not store.path.exists()
    asyncio.run(run())


def test_guest_lifetime_matches_fixed_cookie_expiry(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    app = create_app(tmp_path, 0, auth_required=True)
    gid, _ = app.state.guests.create()
    expires = app.state.guests._stores[gid][1]
    assert app.state.guests.get(app.state.guests.make_cookie(gid))
    assert app.state.guests._stores[gid][1] == expires


def test_full_submission_rehearsal_with_five_scenarios_and_export(tmp_path):
    app = create_app(tmp_path, 0, auth_required=False)
    with TestClient(app) as client:
        client.post("/api/v1/judge/inspect", json={"agent_id": "planner"}).raise_for_status()
        normal = _verified_task(app)
        client.post(f"/api/v1/tasks/{normal}/approve").raise_for_status()
        assert client.post("/api/v1/scenarios/impersonation").json()["rejected"]
        assert client.post("/api/v1/scenarios/fake-reviews").json()["accepted"] == 0
        assert client.post("/api/v1/scenarios/valid-review").json()["accepted"] == 1
        bad = _verified_task(app, bad=True)
        client.post(f"/api/v1/tasks/{bad}/approve").raise_for_status()
        assert client.post("/api/v1/scenarios/collusion").json()["outcome"] == "BLOCKED"
        baseline = client.post("/api/v1/scenarios/late-cheat").json()
        client.post(f"/api/v1/tasks/{baseline['good_task_id']}/approve").raise_for_status()
        late = client.post("/api/v1/scenarios/late-cheat").json()
        assert late["outcome"] == "CONTAINED"
        client.post(f"/api/v1/tasks/{late['cheat_task_id']}/approve").raise_for_status()
        # Accepted reviews from before a key rotation must remain verifiable.
        client.post("/api/v1/agents/auditor/rotate-key").raise_for_status()
        assert client.post("/api/v1/scenarios/valid-review").json()["accepted"] == 1
        bundle = client.get("/api/v1/export").json()
        checks = verify_bundle(bundle, client.get("/api/v1/network-identity").json()["fingerprint"])
        assert len(checks) == 10 and all(ok for _, ok, _ in checks), checks
        judge = client.post("/api/v1/judge/evidence-export").json()
        assert judge["completed_count"] == 9
        assert judge["scorecard"]["attacks_contained"] == 3
        assert judge["advanced_attacks"]["contained"] == 2
        assert judge["scorecard"]["fake_trust_gained"] == 0
