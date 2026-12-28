"""Regression coverage for request parsing, lifecycle, and developer workflows."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from backend.app.ai.intent_extractor import extract_request
from backend.app.ai.schemas import LLMIntentOutput
from backend.app.main import create_app

REQ = {"text": "robotics", "seats": 30, "allowed": ["09:00", "10:00"], "manual": True}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_LLM_PROVIDER", "offline")
    with TestClient(create_app(tmp_path, 0)) as client:
        yield client


@pytest.mark.parametrize("body", [
    {}, [], None, {**REQ, "seats": -1}, {**REQ, "score": 100},
    {**REQ, "allowed": ["09:00", "09:00"]},
    {"request": "robotics", "allowed": ["09:00", "09:00"]},
    {"request": "  "},
])
def test_v1_validation_returns_structured_422(client, body):
    response = client.post("/api/v1/tasks", json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert client.get("/api/v1/tasks").json()["count"] == 0


def test_malformed_json_and_unknown_step(client):
    assert client.post("/api/v1/tasks", content="{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/v1/tasks/missing/step").status_code == 404


@pytest.mark.parametrize("text, slots", [
    ("robotics Monday 9–11 AM", ["09:00", "10:00"]),
    ("robotics 9-11am", ["09:00", "10:00"]),
    ("robotics from 09:00 to 11:00", ["09:00", "10:00"]),
    ("robotics between 9:30 AM and 11 AM", ["10:00"]),
    ("robotics between 10 AM and 12 PM", ["10:00", "11:00"]),
    ("robotics at 9", ["09:00"]),
    ("robotics at 9:00", ["09:00"]),
    ("Robotics for 30 students on Monday from 9 am to 11 am, finishing before noon", ["09:00", "10:00"]),
    ("Robotics for 30 students aged 9-10 on Monday at 11 am", ["11:00"]),
])
def test_time_windows_preserve_full_hour_constraints(client, text, slots):
    parsed = client.post("/api/v1/parse", json={"text": text}).json()
    assert parsed["extracted"]["allowed"] == slots
    assert not parsed["extracted"]["needs_clarification"]
    response = client.post("/api/v1/tasks", json={"request": text, "manual": True})
    assert response.status_code == 200
    assert response.json()["request"]["allowed"] == slots


@pytest.mark.parametrize("text", [
    "robotics on Saturday at 10 AM", "robotics on Sunday",
    "robotics for 600 students", "robotics for 1000 students", "robotics for 0 students",
    "robotics for -5 students", "robotics at 9:00 PM", "robotics between 9 PM and 11 PM",
    "robotics between 9:30 AM and 10 AM", "robotics at 25:00", "robotics at noon",
])
def test_unsupported_constraints_require_clarification(client, text):
    parsed = client.post("/api/v1/parse", json={"text": text}).json()
    assert parsed["extracted"]["needs_clarification"]
    assert parsed["scout_match"]["status"] == "NEEDS_CLARIFICATION"
    assert client.post("/api/v1/tasks", json={"request": text, "manual": True}).status_code == 409


def test_long_natural_request_keeps_activity(client):
    text = "Please arrange a workshop. " + "We need an available room. " * 6 + "The activity is robotics."
    response = client.post("/api/v1/tasks", json={"request": text, "manual": True})
    assert response.status_code == 200
    task = response.json()
    result = client.post(f"/api/v1/tasks/{task['id']}/step").json()
    assert result["accepted"]["interpret"]["body"]["output"]["activity"] == "robotics"


def test_empty_llm_slots_do_not_become_default_slots(monkeypatch):
    monkeypatch.setenv("RELAY_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("RELAY_LLM_MODEL", "test")
    monkeypatch.setattr("backend.app.ai.intent_extractor.call_llm", lambda *args: LLMIntentOutput(activity_text="robotics", allowed=[]))
    result = extract_request("robotics workshop")
    assert result["allowed"] == [] and result["needs_clarification"]


@pytest.mark.parametrize("phrase, count", [("twenty-five", 25), ("thirty five", 35), ("one hundred and twenty", 120), ("five hundred", 500)])
def test_written_student_counts(phrase, count, monkeypatch):
    monkeypatch.setenv("RELAY_LLM_PROVIDER", "offline")
    assert extract_request(f"robotics for {phrase} students")["seats"] == count


def test_ai_preserves_explicit_constraints(monkeypatch):
    monkeypatch.setenv("RELAY_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("RELAY_LLM_MODEL", "test")
    monkeypatch.setattr("backend.app.ai.intent_extractor.call_llm", lambda *args: LLMIntentOutput(activity_text="robotics", seats=30, allowed=["11:00"]))
    result = extract_request("robotics for 36 students from 9 to 11 AM")
    assert result["seats"] == 36 and result["allowed"] == ["09:00", "10:00"]


def test_manual_execution_failure_releases_assignment(tmp_path, monkeypatch):
    def broken(*args):
        raise RuntimeError("test worker failure")
    monkeypatch.setattr("backend.app.main.execute", broken)
    app = create_app(tmp_path, 0)
    with TestClient(app, raise_server_exceptions=False) as client:
        tid = client.post("/api/v1/tasks", json=REQ).json()["id"]
        assert client.post(f"/api/v1/tasks/{tid}/step").status_code == 500
        task = client.get(f"/api/v1/tasks/{tid}").json()
        assert task["status"] == "FAILED" and task["assignment"] is None
        assert client.post("/api/v1/tasks", json=REQ).status_code == 200


def test_shutdown_stops_running_task(tmp_path):
    app = create_app(tmp_path, 60)
    with TestClient(app) as client:
        tid = client.post("/api/v1/tasks", json={**REQ, "manual": False}).json()["id"]
    task = app.state.db.read()["tasks"][0]
    assert task["id"] == tid and task["status"] == "STOPPED"
    assert task["assignment"] is None


def test_stop_and_reset_discard_inflight_work(tmp_path):
    from backend.app.core.orchestrator import decide
    from backend.app.schemas.tasks import Job
    app = create_app(tmp_path, 0.02)
    async def run():
        before = set(asyncio.all_tasks())
        app.state.launch(Job(**{**REQ, "manual": False}))
        await asyncio.sleep(0)
        with app.state.db.edit() as state:
            decide(state, state["tasks"][0], "stop", "Reset rehearsal")
        fresh = app.state.db.fresh()
        spawned = set(asyncio.all_tasks()) - before
        if spawned:
            await asyncio.wait_for(asyncio.gather(*spawned), timeout=2.0)
        assert app.state.db.read()["id"] == fresh["id"]
        assert app.state.db.read()["tasks"] == []
    asyncio.run(run())


def test_empty_approval_body_records_approval_reason(client):
    tid = client.post("/api/v1/tasks", json=REQ).json()["id"]
    for _ in range(3):
        client.post(f"/api/v1/tasks/{tid}/step").raise_for_status()
    task = client.post(f"/api/v1/tasks/{tid}/approve", json={}).json()
    assert task["events"][-1]["detail"] == "Approved by operator"


@pytest.mark.parametrize("proof", [
    {"profile": {"skill": "schedule"}},
    {"profile": {"id": "external", "skill": "schedule", "public": "bad"}, "nonce": []},
])
def test_malformed_enrolment_proof_is_a_client_error(client, proof):
    response = client.post("/api/v1/agents/enrol", json={"proof": proof, "signature": "invalid"})
    assert response.status_code == 409


def test_local_agent_metadata_and_network_health(client):
    agent = client.post("/api/v1/agents/register", json={"name": "New Reviewer", "owner": "Lab", "capability": "review"}).json()
    assert agent["synthetic_seed"] is False
    assert agent["permissions"] == ["comment"]
    assert client.get("/api/v1/dashboard").json()["network_health"] == "Healthy"
    client.post("/api/v1/agents/scout/quarantine").raise_for_status()
    assert client.get("/api/v1/dashboard").json()["network_health"] == "Degraded"


def test_api_reference_is_offline_and_describes_task_inputs(client):
    response = client.get("/docs")
    assert response.status_code == 200
    assert "/api/v1/tasks" in response.text
    assert "<script" not in response.text
    schema = client.get("/openapi.json").json()
    body = schema["paths"]["/api/v1/tasks"]["post"]["requestBody"]
    assert len(body["content"]["application/json"]["schema"]["anyOf"]) == 2


def test_preserved_development_host_and_origin(client):
    response = client.post("/api/v1/parse", json={"text": "robotics"}, headers={
        "host": "127.0.0.1:5175", "origin": "http://127.0.0.1:5175",
    })
    assert response.status_code == 200
    assert client.post("/api/v1/sessions", headers={"origin": "http://untrusted.example"}).status_code == 403
