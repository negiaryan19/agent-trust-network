import copy

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from backend.app.identity.signatures import sign
from backend.app.main import create_app


def test_registration_challenge_and_duplicate_rejection(lab):
    reg, s, _ = lab
    snapshot = copy.deepcopy(s["agents"]["planner"])
    enrolment = snapshot["enrolment"]
    with pytest.raises(ValueError, match="altered"):
        reg.enrol(s["agents"], enrolment["body"], enrolment["signature"])
    with pytest.raises(ValueError, match="already bound"):
        reg.register(s["agents"], "planner", "Copy", "Owner", "schedule", 90, "planner")
    assert s["agents"]["planner"] == snapshot


def test_v1_two_step_challenge_response_enrolment(tmp_path):
    with TestClient(create_app(tmp_path, 0)) as c:
        priv = Ed25519PrivateKey.generate()
        pub_hex = priv.public_key().public_bytes_raw().hex()
        proof = c.post(
            "/api/v1/agents/challenge",
            json={
                "id": "ext-planner-1",
                "name": "External Planner",
                "owner": "STEM Club",
                "public_key": pub_hex,
                "capability": "schedule",
            },
        ).json()
        assert proof["profile"]["scores"]["schedule"] == 60
        bad_sig = sign(Ed25519PrivateKey.generate(), proof)
        assert c.post("/api/v1/agents/enrol", json={"proof": proof, "signature": bad_sig}).status_code == 409

        proof2 = c.post(
            "/api/v1/agents/challenge",
            json={
                "id": "ext-planner-1",
                "name": "External Planner",
                "owner": "STEM Club",
                "public_key": pub_hex,
                "capability": "schedule",
            },
        ).json()
        good_sig = sign(priv, proof2)
        enrolled = c.post("/api/v1/agents/enrol", json={"proof": proof2, "signature": good_sig})
        assert enrolled.status_code == 200 and enrolled.json()["approved"] is True
        assert enrolled.json()["external_key"] is True
        assert c.post("/api/v1/agents/enrol", json={"proof": proof2, "signature": good_sig}).status_code == 409
