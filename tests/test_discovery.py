from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from backend.app.core.discovery import discover
from backend.app.core.orchestrator import dispatch, toggle
from backend.app.identity.signatures import sign
from backend.app.main import create_app


def test_ranking_quarantine_permissions_and_self_verify(lab):
    _, s, t = lab
    agents = s["agents"]
    winner, rows = discover(agents, "schedule", [], False, exclude_self_of="planner")
    assert winner == "reserve"
    planner_row = next(r for r in rows if r["id"] == "planner")
    assert "cannot verify own work" in planner_row["reasons"]

    # Secondary capability ("review") matches non-review agents like Auditor
    _, rev_rows = discover(agents, "review", [], False)
    aud_row = next(r for r in rev_rows if r["id"] == "auditor")
    assert aud_row["status"] in ("selected", "eligible")

    toggle(s, "planner", True)
    assert discover(agents, "schedule", [], False)[0] == "reserve"
    agents["reserve"]["permissions"] = ["comment"]
    assert discover(agents, "schedule", [], False)[0] is None
    agents["scout"]["online"] = False
    assert not dispatch(s, t) and t["status"] == "FAILED"


def test_external_enrolled_agent_excluded_from_local_dispatch(tmp_path):
    with TestClient(create_app(tmp_path, 0)) as c:
        priv = Ed25519PrivateKey.generate()
        pub_hex = priv.public_key().public_bytes_raw().hex()
        proof = c.post(
            "/api/v1/agents/challenge",
            json={
                "id": "ext-only",
                "name": "External Only",
                "owner": "Remote Lab",
                "public_key": pub_hex,
                "capability": "schedule",
            },
        ).json()
        c.post(
            "/api/v1/agents/enrol",
            json={"proof": proof, "signature": sign(priv, proof), "approve_owner": True},
        ).raise_for_status()
        res = c.post("/api/v1/discovery/search", json={"required_capability": "schedule"}).json()
        row = next(x for x in res["candidates"] if x["id"] == "ext-only")
        assert "external signing endpoint not connected" in row["reasons"]
