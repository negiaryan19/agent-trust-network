import time

from fastapi.testclient import TestClient

from backend.app.main import create_app

REQ = {"text": "robotics", "seats": 30, "allowed": ["09:00", "10:00"], "manual": True}


def test_legacy_api_and_background_recovery(tmp_path):
    with TestClient(create_app(tmp_path, 0.001)) as c:
        assert c.get("/").status_code == 200
        assert c.post("/api/tasks", json={**REQ, "seats": -1}).status_code == 422
        assert c.post("/api/tasks", json={**REQ, "score": 100}).status_code == 422
        agent = c.post("/api/agents/register", json={"name": "Other", "owner": "Lab"}).json()
        assert agent["scores"]["schedule"] == 60 and "private" not in str(agent)

        t = c.post("/api/tasks", json=REQ).json()
        path = "/api/tasks/" + t["id"]
        assert c.post("/api/sessions").status_code == 409
        for _ in range(3):
            t = c.post(path + "/step").json()
        assert t["status"] == "AWAITING_APPROVAL" and "final" not in t
        assert c.post(path + "/decision", json={"action": "reject", "reason": "Wrong room"}).json()["status"] == "REJECTED"
        assert not c.get("/api/state").json()["credits"]
        assert c.post(path + "/decision", json={"action": "approve"}).status_code == 409

        c.post("/api/scenarios/bad-work").raise_for_status()
        for _ in range(200):
            t = c.get("/api/state").json()["tasks"][0]
            if t["status"] != "RUNNING":
                break
            time.sleep(0.01)
        assert t["attempt"] == 2 and t["status"] == "AWAITING_APPROVAL"
        assert c.post("/api/tasks/" + t["id"] + "/decision", json={"action": "approve"}).json()["final"]["room"] == "B"


def test_v1_endpoints_validation_stop_reviews_and_export(tmp_path):
    with TestClient(create_app(tmp_path, 0)) as c:
        assert c.get("/api/v1/health").json()["status"] == "ok"
        assert c.get("/api/v1/agents/missing").status_code == 404
        assert c.get("/api/v1/tasks/missing").status_code == 404
        assert c.post("/api/v1/sessions", headers={"origin": "http://evil.example"}).status_code == 403
        assert c.post("/api/v1/tasks", json={"request": "robotics workshop between 9 PM and 11 PM", "manual": True}).status_code == 409
        assert c.post("/api/v1/tasks", json={"request": "robotics workshop on Tuesday at 09:00", "manual": True}).status_code == 409

        parsed = c.post("/api/v1/parse", json={"text": "biology slides for 36 students at 09:00"}).json()
        assert parsed["scout_match"]["activity"] == "microscopy" and parsed["extracted"]["seats"] == 36

        t_stop = c.post("/api/v1/tasks", json=REQ).json()
        t_stop = c.post(f"/api/v1/tasks/{t_stop['id']}/step").json()
        c.post(f"/api/v1/tasks/{t_stop['id']}/stop", json={"reason": "Demo"}).raise_for_status()
        assert c.post(f"/api/v1/tasks/{t_stop['id']}/step").json()["status"] == "STOPPED"

        t = c.post("/api/v1/tasks", json=REQ).json()
        for _ in range(3):
            t = c.post(f"/api/v1/tasks/{t['id']}/step").json()
        art_id = t["accepted"]["schedule"]["body"]["message"]
        assert c.post("/api/v1/reviews", json={"task_id": t["id"], "reviewer_id": "auditor", "author_id": "planner", "artifact_id": art_id}).json()["result"] == "Task incomplete"
        c.post(f"/api/v1/tasks/{t['id']}/approve", json={}).raise_for_status()
        assert c.post("/api/v1/reviews", json={"task_id": t["id"], "reviewer_id": "auditor", "author_id": "planner", "artifact_id": art_id}).json()["result"] == "Accepted"
        assert c.post("/api/v1/reviews", json={"task_id": t["id"], "reviewer_id": "peer1", "author_id": "planner", "artifact_id": art_id}).json()["result"] == "Reviewer did not participate"

        c.post("/api/v1/agents/planner/quarantine").raise_for_status()
        assert c.post("/api/v1/discovery/search", json={"required_capability": "schedule"}).json()["selected"] == "reserve"
        c.post("/api/v1/agents/planner/restore").raise_for_status()
        assert c.get(f"/api/v1/tasks/{t_stop['id']}").json()["status"] == "STOPPED"

        assert c.get("/api/v1/dashboard").json()["metrics"]["completed_tasks"] == 1
        assert c.get("/api/v1/audit").json()["count"] >= 5
        assert c.get("/api/v1/incidents").json()["count"] >= 2
        assert c.get("/api/v1/trust-events?agent_id=planner").json()["count"] == 1
        exp = c.get("/api/v1/export")
        assert exp.status_code == 200 and "BEGIN PRIVATE KEY" not in exp.text
        c.post("/api/v1/sessions").raise_for_status()
        assert len(c.get("/api/v1/sessions").json()["sessions"]) == 2
