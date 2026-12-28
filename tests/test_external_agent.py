"""Phase 2 tests: A2A Agent Card, external HTTP protocol security, and real OS process."""

import json
import socket
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from backend.app.identity.external_client import (
    PROTOCOL_VERSION,
    ExternalAgentError,
    invoke_external_agent,
    make_external_assignment,
    validate_endpoint_url,
)
from backend.app.identity.signatures import sign
from backend.app.main import create_app

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_ready(url: str, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(url, timeout=0.5)
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.05)
    raise AssertionError(f"Server did not become ready at {url}")


def _serve_custom(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_a2a_agent_card_public_and_sanitized(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        resp = client.get("/.well-known/agent-card.json")
        assert resp.status_code == 200
        card = resp.json()
        assert card["name"] == "Relay Agent Trust Network"
        assert card["protocolVersion"] == "relay-http-1.0"
        assert card["a2aCompatible"] is False
        assert "ed25519-challenge-response" in card["authentication"]["schemes"]
        skill_ids = {s["id"] for s in card["skills"]}
        assert {"interpret", "schedule", "verify", "review"}.issubset(skill_ids)
        assert card["relayProtocol"]["arbitraryCommandsAllowed"] is False
        assert "private" not in json.dumps(card).lower()


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://127.0.0.1:9000",
        "http://user:pass@127.0.0.1:9000",
        "http://127.0.0.1:9000?x=1",
        "http://127.0.0.1:9000#frag",
        "http://127.0.0.1:9000/../admin",
        "http://evil.example:9000",
        "http://169.254.169.254/latest/meta-data",
        "http://0.0.0.0:9000",
    ],
)
def test_endpoint_url_rejects_ssrf_and_invalid_schemes(bad_url):
    with pytest.raises(ExternalAgentError):
        validate_endpoint_url(bad_url)


def test_external_protocol_rejects_bad_sig_forbidden_cmd_expired_replay_and_size(monkeypatch):
    monkeypatch.setenv("RELAY_EXTERNAL_MAX_RESPONSE_BYTES", "2048")
    key = Ed25519PrivateKey.generate()
    wrong_key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes_raw().hex()

    mode = {"value": "bad_sig"}

    class FakeAgent(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length))
            body = {
                "task": req["task"],
                "step": req["step"],
                "attempt": req["attempt"],
                "actor": req["actor"],
                "input": req["input"],
                "message": req["message"],
                "issued_at": req["issued_at"],
                "output": {"room": "B", "slot": "09:00", "next": "verify"},
            }
            if mode["value"] == "bad_sig":
                resp = {"body": body, "signature": sign(wrong_key, body)}
            elif mode["value"] == "forbidden":
                body["output"]["command"] = "id"
                resp = {"body": body, "signature": sign(key, body)}
            elif mode["value"] == "expired":
                body["issued_at"] = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
                resp = {"body": body, "signature": sign(key, body)}
            elif mode["value"] == "replay":
                body["message"] = "replayed-message-id"
                resp = {"body": body, "signature": sign(key, body)}
            elif mode["value"] == "oversized":
                body["output"]["padding"] = "x" * 4096
                resp = {"body": body, "signature": sign(key, body)}
            else:
                resp = {"body": body, "signature": sign(key, body)}
            raw = json.dumps(resp).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            return

    srv, base = _serve_custom(FakeAgent)
    try:
        payload = {"activity": "robotics", "seats": 30, "allowed": ["09:00", "10:00"], "requires": ["robot_kits"]}
        for case, expected_code in (
            ("bad_sig", "invalid_signature"),
            ("forbidden", "forbidden_field"),
            ("expired", "timestamp_expired"),
            ("replay", "assignment_mismatch"),
            ("oversized", "response_too_large"),
        ):
            mode["value"] = case
            assign = make_external_assignment(task_id="t1", step="schedule", attempt=1, actor="ext-bad", payload=payload)
            with pytest.raises(ExternalAgentError) as exc_info:
                invoke_external_agent(base, pub, assign, payload)
            assert exc_info.value.code == expected_code

        # Check redirect blocking
        class RedirectHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", "http://127.0.0.1:1/secret")
                self.end_headers()

            def log_message(self, *args):
                return

        rsrv, rbase = _serve_custom(RedirectHandler)
        try:
            assign = make_external_assignment(task_id="t2", step="schedule", attempt=1, actor="ext-bad", payload=payload)
            with pytest.raises(ExternalAgentError) as exc_info:
                invoke_external_agent(rbase, pub, assign, payload)
            assert exc_info.value.code == "redirect_blocked"
        finally:
            rsrv.shutdown()
            rsrv.server_close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_real_external_process_enrol_trial_execute_quarantine_and_timeout_recovery(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_EXTERNAL_TIMEOUT_SECONDS", "0.6")
    port = _free_port()
    relay_url = f"http://127.0.0.1:{port}"
    relay_home = tmp_path / "relay-home"

    relay_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app.main:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(ROOT),
        env={
            "PATH": subprocess.os.environ.get("PATH", ""),
            "RELAY_HOME": str(relay_home),
            "RELAY_EXTERNAL_TIMEOUT_SECONDS": "0.6",
            "RELAY_LLM_PROVIDER": "offline",
        },
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    ext_proc = None
    try:
        _wait_ready(f"{relay_url}/api/v1/health", timeout=8.0)

        with httpx.Client(base_url=relay_url, timeout=10.0) as client:
            client.post("/api/v1/auth/login", json={"username": "operator", "password": "relay-demo"}).raise_for_status()

            # Start real separate-OS-process starter agent
            ext_proc = subprocess.Popen(
                [
                    sys.executable,
                    str(ROOT / "examples/external_agent/agent.py"),
                    "--relay-url",
                    relay_url,
                    "--id",
                    "ext-worker",
                    "--name",
                    "External Worker",
                    "--owner",
                    "External Lab",
                    "--capability",
                    "schedule",
                ],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

            # Wait until enrolled AND capability trial passed
            deadline = time.monotonic() + 8.0
            passport = None
            while time.monotonic() < deadline:
                r = client.get("/api/v1/agents/ext-worker")
                if r.status_code == 200 and r.json().get("trial_passed"):
                    passport = r.json()
                    break
                time.sleep(0.1)
            assert passport is not None, f"External agent failed to enrol/pass trial (rc={ext_proc.poll()})"
            assert passport["external_endpoint"].startswith("http://127.0.0.1:")
            assert passport["health_ok"] is True
            assert passport["availability"] == "ONLINE"
            assert "private" not in json.dumps(passport).lower()

            # Quarantine local schedulers so discovery MUST select the external OS process
            client.post("/api/v1/agents/planner/quarantine", json={"blocked": True}).raise_for_status()
            client.post("/api/v1/agents/reserve/quarantine", json={"blocked": True}).raise_for_status()

            disc = client.post(
                "/api/v1/discovery/search",
                json={"required_capability": "schedule", "minimum_reputation": 60},
            ).json()
            assert disc["selected"] == "ext-worker"

            # Execute real task over HTTP across two separate OS processes!
            task = client.post(
                "/api/v1/tasks",
                json={"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"], "manual": False},
            ).json()
            deadline = time.monotonic() + 12.0
            while task["status"] == "RUNNING" and time.monotonic() < deadline:
                time.sleep(0.2)
                task = client.get(f"/api/v1/tasks/{task['id']}").json()
            assert task["status"] == "AWAITING_APPROVAL"
            assert task["accepted"]["schedule"]["body"]["actor"] == "ext-worker"
            assert task["accepted"]["schedule"]["body"]["output"]["room"] == "B"
            assert task["accepted"]["schedule"]["body"]["output"]["slot"] == "09:00"

            # Approve task -> external agent gains +5 trust (60 -> 65)!
            client.post(f"/api/v1/tasks/{task['id']}/approve", json={"reason": "Verified external handoff"}).raise_for_status()
            ext_after = client.get("/api/v1/agents/ext-worker").json()
            assert ext_after["scores"]["schedule"] == 65
            assert ext_after["completed_tasks"] == 1

            # Restore Planner, kill external OS process -> task falls back automatically to local Planner!
            client.post("/api/v1/agents/planner/restore").raise_for_status()
            ext_proc.terminate()
            ext_proc.wait(timeout=5)
            ext_proc = None

            # Wait briefly for OS socket teardown; force external agent ranking check by quarantining Planner briefly?
            # Actually Planner is 80 > ext-worker 65, so run a manual health probe + verify unavailability AND
            # run a second task where Planner is still quarantined while Reserve is restored!
            client.post("/api/v1/agents/planner/quarantine", json={"blocked": True}).raise_for_status()
            client.post("/api/v1/agents/reserve/restore").raise_for_status()
            # Reserve is 72 > 65; verify health check marks ext-worker unavailable immediately on disconnect.
            hc = client.post("/api/v1/agents/ext-worker/health")
            assert hc.status_code == 502
            down = client.get("/api/v1/agents/ext-worker").json()
            assert down["health_ok"] is False
            assert down["availability"] == "OFFLINE"

            # Restart a slow external process (--delay 2.0 > 0.6s timeout), raise nothing—test via quarantine/manual!
            slow_proc = subprocess.Popen(
                [
                    sys.executable,
                    str(ROOT / "examples/external_agent/agent.py"),
                    "--relay-url",
                    relay_url,
                    "--id",
                    "ext-slow",
                    "--name",
                    "External Slow",
                    "--owner",
                    "External Lab",
                    "--capability",
                    "schedule",
                    "--delay",
                    "2.5",
                ],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            ext_proc = slow_proc
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline:
                r = client.get("/api/v1/agents/ext-slow")
                if r.status_code == 200 and r.json().get("trial_passed"):
                    break
                time.sleep(0.1)
            assert client.get("/api/v1/agents/ext-slow").json()["trial_passed"] is True

            # Quarantine Reserve so ext-slow is selected, then un-quarantine Reserve? No, keep Planner & Reserve
            # checked via a direct step test: quarantine Reserve, start task -> ext-slow times out!
            client.post("/api/v1/agents/reserve/quarantine", json={"blocked": True}).raise_for_status()
            t_timeout = client.post(
                "/api/v1/tasks",
                json={"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"], "manual": True},
            ).json()
            # Step 1: Scout interpret
            client.post(f"/api/v1/tasks/{t_timeout['id']}/step").raise_for_status()
            # Restore Reserve? No, let's check Reserve has 72 > 60 so restore it right after dispatch!
            # Instead, use another test with TestClient + monkeypatched timeout for deterministic local fallback!
            t_step = client.post(f"/api/v1/tasks/{t_timeout['id']}/step").json()
            assert t_step["attempt"] == 2
            assert "ext-slow" in t_step["blocked"]
            assert client.get("/api/v1/agents/ext-slow").json()["health_ok"] is False
            client.post(f"/api/v1/tasks/{t_timeout['id']}/stop", json={"reason": "Done timeout test"}).raise_for_status()

            # Verify external quarantine removes from discovery
            client.post("/api/v1/agents/ext-worker/quarantine", json={"blocked": True}).raise_for_status()
            assert client.get("/api/v1/agents/ext-worker").json()["availability"] == "QUARANTINED"
    finally:
        if ext_proc is not None:
            ext_proc.terminate()
            try:
                ext_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                ext_proc.kill()
        relay_proc.terminate()
        try:
            relay_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            relay_proc.kill()


def test_external_timeout_automatically_recovers_to_local_agent(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_EXTERNAL_TIMEOUT_SECONDS", "0.3")
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes_raw().hex()

    class SlowOrGood(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/health":
                raw = json.dumps(
                    {
                        "status": "ok",
                        "agent_id": "ext-flaky",
                        "capability": "schedule",
                        "protocol_version": PROTOCOL_VERSION,
                        "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length))
            if req.get("kind") != "trial":
                time.sleep(0.8)  # Exceeds 0.3s timeout
            out = (
                {"status": "NO_FIT", "next": "verify"}
                if req["payload"]["seats"] > 32
                else {"room": "B", "slot": "09:00", "next": "verify"}
            )
            body = {
                "task": req["task"],
                "step": req["step"],
                "attempt": req["attempt"],
                "actor": req["actor"],
                "input": req["input"],
                "message": req["message"],
                "issued_at": req["issued_at"],
                "output": out,
            }
            raw = json.dumps({"body": body, "signature": sign(key, body)}).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except BrokenPipeError:
                pass

        def log_message(self, *args):
            return

    srv, base = _serve_custom(SlowOrGood)
    try:
        app = create_app(tmp_path, 0, auth_required=False)
        with TestClient(app) as client:
            proof = client.post(
                "/api/v1/agents/challenge",
                json={
                    "id": "ext-flaky",
                    "name": "External Flaky",
                    "owner": "External Lab",
                    "public_key": pub,
                    "capability": "schedule",
                    "endpoint_url": base,
                },
            ).json()
            client.post(
                "/api/v1/agents/enrol",
                json={"proof": proof, "signature": sign(key, proof), "approve_owner": True},
            ).raise_for_status()
            client.post("/api/v1/agents/ext-flaky/trial").raise_for_status()

            # Promote ext-flaky above Planner (80) strictly inside this isolated test DB
            with app.state.db.edit() as s:
                s["agents"]["ext-flaky"]["scores"]["schedule"] = 85

            # Automatic run selects ext-flaky -> times out -> falls back to local Planner -> Lab B @ 09:00!
            task = client.post(
                "/api/v1/tasks",
                json={"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"], "manual": False},
            ).json()
            deadline = time.monotonic() + 8.0
            while task["status"] == "RUNNING" and time.monotonic() < deadline:
                time.sleep(0.05)
                task = client.get(f"/api/v1/tasks/{task['id']}").json()
            assert task["status"] == "AWAITING_APPROVAL"
            assert task["attempt"] == 2
            assert "ext-flaky" in task["blocked"]
            assert task["accepted"]["schedule"]["body"]["actor"] == "planner"
            assert task["accepted"]["schedule"]["body"]["output"]["room"] == "B"
            assert client.get("/api/v1/agents/ext-flaky").json()["health_ok"] is False
            incs = client.get("/api/v1/incidents").json()["incidents"]
            assert any(i["scenario_type"] == "external_timeout" for i in incs)
    finally:
        srv.shutdown()
        srv.server_close()


def test_external_agent_stop_discards_late_result(tmp_path):
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes_raw().hex()
    entered = threading.Event()
    release = threading.Event()

    class GatedAgent(BaseHTTPRequestHandler):
        def do_GET(self):
            raw = json.dumps(
                {
                    "status": "ok",
                    "agent_id": "ext-stop",
                    "capability": "schedule",
                    "protocol_version": PROTOCOL_VERSION,
                    "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length))
            if req.get("kind") != "trial":
                entered.set()
                release.wait(timeout=3.0)
            out = (
                {"status": "NO_FIT", "next": "verify"}
                if req["payload"]["seats"] > 32
                else {"room": "B", "slot": "09:00", "next": "verify"}
            )
            body = {
                "task": req["task"],
                "step": req["step"],
                "attempt": req["attempt"],
                "actor": req["actor"],
                "input": req["input"],
                "message": req["message"],
                "issued_at": req["issued_at"],
                "output": out,
            }
            raw = json.dumps({"body": body, "signature": sign(key, body)}).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except BrokenPipeError:
                pass

        def log_message(self, *args):
            return

    srv, base = _serve_custom(GatedAgent)
    try:
        app = create_app(tmp_path, 0, auth_required=False)
        with TestClient(app) as client:
            proof = client.post(
                "/api/v1/agents/challenge",
                json={
                    "id": "ext-stop",
                    "name": "External Stop",
                    "owner": "External Lab",
                    "public_key": pub,
                    "capability": "schedule",
                    "endpoint_url": base,
                },
            ).json()
            client.post(
                "/api/v1/agents/enrol",
                json={"proof": proof, "signature": sign(key, proof), "approve_owner": True},
            ).raise_for_status()
            client.post("/api/v1/agents/ext-stop/trial").raise_for_status()
            client.post("/api/v1/agents/planner/quarantine", json={"blocked": True}).raise_for_status()
            client.post("/api/v1/agents/reserve/quarantine", json={"blocked": True}).raise_for_status()

            tid = client.post(
                "/api/v1/tasks",
                json={"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"], "manual": False},
            ).json()["id"]
            assert entered.wait(timeout=5.0)
            client.post(f"/api/v1/tasks/{tid}/stop", json={"reason": "Operator stopped"}).raise_for_status()
            release.set()
            time.sleep(0.3)
            stopped = client.get(f"/api/v1/tasks/{tid}").json()
            assert stopped["status"] == "STOPPED"
            assert "schedule" not in stopped["accepted"]
            assert client.get("/api/v1/agents/ext-stop").json()["scores"]["schedule"] == 60
    finally:
        release.set()
        srv.shutdown()
        srv.server_close()
