import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app.core.orchestrator import decide
from backend.app.database import Store
from backend.app.main import create_app
from tests.conftest import complete_task


def test_capability_trust_isolation_and_idempotency(lab):
    reg, s, t = lab
    complete_task(reg, s, t)
    decide(s, t, "approve", "")
    assert s["agents"]["planner"]["scores"] == {"schedule": 85, "review": 60}
    assert s["agents"]["scout"]["scores"] == {"interpret": 89, "review": 60}
    assert s["agents"]["auditor"]["scores"] == {"verify": 96, "review": 60}
    assert len(s["credits"]) == 3


def test_sqlite_constraints_and_immutable_artifact_timestamps(tmp_path):
    with TestClient(create_app(tmp_path, 0)) as c:
        t = c.post(
            "/api/v1/tasks",
            json={"request": "robotics workshop for 30 students between 9 AM and 11 AM", "manual": True},
        ).json()
        t = c.post(f"/api/v1/tasks/{t['id']}/step").json()
        conn = sqlite3.connect(tmp_path / "demo.sqlite3")
        first_ts = conn.execute("SELECT created_at FROM artifacts WHERE step='interpret'").fetchone()[0]
        conn.close()
        for _ in range(2):
            t = c.post(f"/api/v1/tasks/{t['id']}/step").json()
        c.post(f"/api/v1/tasks/{t['id']}/approve", json={}).raise_for_status()
        c.post("/api/v1/scenarios/valid-review").raise_for_status()

    conn = sqlite3.connect(tmp_path / "demo.sqlite3")
    try:
        assert conn.execute("SELECT created_at FROM artifacts WHERE step='interpret'").fetchone()[0] == first_ts
        assert conn.execute("SELECT COUNT(*) FROM agents").fetchone()[0] == 9
        assert conn.execute("SELECT COUNT(*) FROM trust_events").fetchone()[0] == 3
        row = conn.execute("SELECT * FROM trust_events LIMIT 1").fetchone()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO trust_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (row[0], "dup", *row[2:]))
        rrow = conn.execute("SELECT * FROM reviews LIMIT 1").fetchone()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (rrow[0], "dup-r", *rrow[2:]))
    finally:
        conn.close()


def test_legacy_snapshot_migration(tmp_path):
    path = tmp_path / "demo.sqlite3"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE sessions(n INTEGER PRIMARY KEY, body TEXT NOT NULL)")
    conn.execute(
        "INSERT INTO sessions(body) VALUES (?)",
        (
            json.dumps(
                {
                    "id": "legacy",
                    "agents": {
                        "scout": {
                            "id": "scout", "name": "Scout", "owner": "North School",
                            "handler": "scout", "endpoint": "local://scout",
                            "public": "00" * 32, "skill": "interpret",
                            "permissions": ["read_catalogue", "comment"],
                            "scores": {"interpret": 84, "review": 60},
                            "approved": True, "quarantined": False, "online": True,
                            "fingerprint": "00000000000000",
                        }
                    },
                    "tasks": [], "reports": [], "reviews": [], "seen": [], "credits": [],
                }
            ),
        ),
    )
    conn.commit()
    conn.close()
    migrated = Store(tmp_path).read()
    assert migrated["id"] == "legacy" and migrated["incidents"] == []
