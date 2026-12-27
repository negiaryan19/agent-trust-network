"""Phase 3 tests: signed evidence bundles and offline tamper verification."""

import copy
import json
import subprocess
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from backend.app.identity.signatures import digest, sign
from backend.app.main import create_app
from scripts.verify_evidence import verify_bundle

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify_evidence.py"


def _produce_rich_bundle(tmp_path) -> tuple[dict, str, object]:
    app = create_app(tmp_path, 0, auth_required=False)
    with TestClient(app) as client:
        # Normal task -> approve
        t = client.post(
            "/api/v1/tasks",
            json={"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"], "manual": True},
        ).json()
        for _ in range(3):
            t = client.post(f"/api/v1/tasks/{t['id']}/step").json()
        client.post(f"/api/v1/tasks/{t['id']}/approve", json={"reason": "Verified"}).raise_for_status()

        # Impersonation + fake reviews + valid review
        client.post("/api/v1/scenarios/impersonation").raise_for_status()
        client.post("/api/v1/scenarios/fake-reviews").raise_for_status()
        client.post("/api/v1/scenarios/valid-review").raise_for_status()

        # Bad work + automatic recovery -> approve
        bad = client.post("/api/v1/scenarios/bad-work").json()
        deadline = time.monotonic() + 5.0
        while bad["status"] == "RUNNING" and time.monotonic() < deadline:
            time.sleep(0.05)
            bad = client.get(f"/api/v1/tasks/{bad['id']}").json()
        client.post(f"/api/v1/tasks/{bad['id']}/approve", json={"reason": "Recovered"}).raise_for_status()

        net = client.get("/api/v1/network-identity").json()
        assert set(net.keys()) == {"id", "algorithm", "public_key", "fingerprint"}
        card_fp = client.get("/.well-known/agent-card.json").json()["relayProtocol"]["networkFingerprint"]
        assert card_fp == net["fingerprint"]

        resp = client.get("/api/v1/export")
        assert resp.status_code == 200
        return resp.json(), net["fingerprint"], app.state.db.registry.keys.network_key()


def _resign(bundle: dict, net_key) -> dict:
    b = copy.deepcopy(bundle)
    b["manifest"]["payload_sha256"] = digest(b["payload"])
    b["manifest"]["counts"] = {
        "agents": len(b["payload"]["agents"]),
        "enrolment_proofs": len(b["payload"]["enrolment_proofs"]),
        "tasks": len(b["payload"]["tasks"]),
        "artifacts": sum(len(t.get("artifacts", [])) for t in b["payload"]["tasks"]),
        "reviews": len(b["payload"].get("reviews", [])),
        "review_attempts": len(b["payload"].get("review_attempts", [])),
        "trust_events": len(b["payload"]["trust_events"]),
        "incidents": len(b["payload"].get("incidents", [])),
        "audit_events": len(b["payload"].get("audit_events", [])),
    }
    b["manifest_signature"] = sign(net_key, b["manifest"])
    return b


def test_signed_bundle_passes_offline_cli_and_detects_wrong_fingerprint(tmp_path):
    bundle, fp, _ = _produce_rich_bundle(tmp_path)
    out = tmp_path / "bundle.json"
    out.write_text(json.dumps(bundle), encoding="utf-8")

    ok = subprocess.run(
        [sys.executable, str(VERIFIER), str(out), "--expected-fingerprint", fp],
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert "PASS: 10/10 offline verification checks passed." in ok.stdout

    wrong = subprocess.run(
        [sys.executable, str(VERIFIER), str(out), "--expected-fingerprint", "00000000000000"],
        capture_output=True,
        text=True,
    )
    assert wrong.returncode != 0
    assert "[FAIL] network_fingerprint" in wrong.stdout


def test_one_byte_payload_change_fails_cli(tmp_path):
    bundle, fp, _ = _produce_rich_bundle(tmp_path)
    raw = json.dumps(bundle)
    assert "robotics workshop" in raw
    tampered = raw.replace("robotics workshop", "robotics worksh0p", 1)
    assert len(tampered) == len(raw)  # Exact single-byte modification
    path = tmp_path / "tampered.json"
    path.write_text(tampered, encoding="utf-8")

    res = subprocess.run(
        [sys.executable, str(VERIFIER), str(path), "--expected-fingerprint", fp],
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "[FAIL] payload_digest_and_counts" in res.stdout


def test_tamper_trust_score_replay_replaced_sig_secrets_and_recovery(tmp_path):
    bundle, fp, net_key = _produce_rich_bundle(tmp_path)

    # 1. Altered trust score (both raw AND re-signed manifest to test semantic check!)
    b_score_raw = copy.deepcopy(bundle)
    b_score_raw["payload"]["agents"]["planner"]["scores"]["schedule"] = 99
    failed_raw = {n for n, ok, _ in verify_bundle(b_score_raw, fp) if not ok}
    assert {"payload_digest_and_counts", "trust_event_consistency"}.issubset(failed_raw)

    b_score_resigned = _resign(b_score_raw, net_key)
    failed_resigned = {n for n, ok, _ in verify_bundle(b_score_resigned, fp) if not ok}
    assert "trust_event_consistency" in failed_resigned

    # 2. Replayed artifact across tasks (re-signed manifest to isolate replay check)
    b_replay = copy.deepcopy(bundle)
    dup_art = copy.deepcopy(b_replay["payload"]["tasks"][0]["artifacts"][0])
    b_replay["payload"]["tasks"][1]["artifacts"].append(dup_art)
    b_replay = _resign(b_replay, net_key)
    failed_replay = {n for n, ok, _ in verify_bundle(b_replay, fp) if not ok}
    assert "message_uniqueness" in failed_replay

    # 3. Replaced manifest signature (signed by attacker key)
    b_sig = copy.deepcopy(bundle)
    attacker = Ed25519PrivateKey.generate()
    b_sig["manifest_signature"] = sign(attacker, b_sig["manifest"])
    failed_sig = {n for n, ok, _ in verify_bundle(b_sig, fp) if not ok}
    assert "manifest_signature" in failed_sig

    # 4. Replaced artifact signature
    b_art_sig = copy.deepcopy(bundle)
    art = b_art_sig["payload"]["tasks"][0]["artifacts"][0]
    art["signature"] = sign(attacker, art["body"])
    b_art_sig = _resign(b_art_sig, net_key)
    failed_art_sig = {n for n, ok, _ in verify_bundle(b_art_sig, fp) if not ok}
    assert "task_artifacts" in failed_art_sig

    # 5. Private key material detection
    b_secret = copy.deepcopy(bundle)
    b_secret["payload"]["agents"]["planner"]["private_key"] = "deadbeef"
    b_secret = _resign(b_secret, net_key)
    failed_secret = {n for n, ok, _ in verify_bundle(b_secret, fp) if not ok}
    assert "no_private_material" in failed_secret

    # 6. Broken recovery chain (blocked actor used in accepted schedule)
    b_rec = copy.deepcopy(bundle)
    bad_task = next(t for t in b_rec["payload"]["tasks"] if t.get("bad"))
    bad_task["accepted"]["schedule"]["body"]["actor"] = "alt-proxy"
    b_rec = _resign(b_rec, net_key)
    failed_rec = {n for n, ok, _ in verify_bundle(b_rec, fp) if not ok}
    assert "recovery_chain" in failed_rec
