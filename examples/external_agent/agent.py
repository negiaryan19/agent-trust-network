#!/usr/bin/env python3
"""Standalone separate-process external AI agent for Relay (Phase 2).

Runs in its own OS process with its own in-memory Ed25519 key pair (private key
never leaves this process), discovers Relay's A2A Agent Card, signs the
challenge-response enrolment proof, serves /health and /execute over HTTP on
127.0.0.1, passes Relay's deterministic capability trial, and handles signed
task assignments until stopped with Ctrl+C.

Example (one command):
    .venv/bin/python examples/external_agent/agent.py
"""

from __future__ import annotations

import argparse
import base64
import http.cookiejar
import json
import os
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PROTOCOL_VERSION = "1.0"
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _canonical_bytes(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sign(private_key: Ed25519PrivateKey, body: dict) -> str:
    return base64.b64encode(private_key.sign(_canonical_bytes(body))).decode()


def _load_schedule_data() -> tuple[list[dict], list[dict]]:
    labs = json.loads((DATA_DIR / "laboratories.json").read_text())["rooms"]
    bookings = json.loads((DATA_DIR / "bookings.json").read_text())
    return labs, bookings


def _solve_schedule(payload: dict) -> dict:
    """Independent scheduling solver running inside the external OS process."""
    labs, bookings = _load_schedule_data()
    occupied = {(b["room"], b["slot"]) for b in bookings}
    seats = int(payload["seats"])
    allowed = sorted(payload["allowed"])
    requires = set(payload.get("requires", []))
    candidates = []
    for slot in allowed:
        for room in labs:
            if (room["id"], slot) in occupied:
                continue
            if room["capacity"] < seats:
                continue
            if not requires.issubset(set(room["equipment"])):
                continue
            candidates.append((slot, room["capacity"], room["id"]))
    if not candidates:
        return {"status": "NO_FIT", "next": "verify"}
    candidates.sort()
    best_slot, _, best_room = candidates[0]
    return {"room": best_room, "slot": best_slot, "next": "verify"}


def _solve_interpret(payload: dict) -> dict:
    text = str(payload.get("text", "")).lower()
    if any(k in text for k in ("robot", "sensor", "automation", "coding")):
        return {
            "activity": "robotics",
            "requires": ["robot_kits"],
            "seats": payload["seats"],
            "allowed": payload["allowed"],
            "similarity": 1.0,
            "next": "schedule",
        }
    if any(k in text for k in ("biology", "microscope", "slide", "cell")):
        return {
            "activity": "microscopy",
            "requires": ["microscopes"],
            "seats": payload["seats"],
            "allowed": payload["allowed"],
            "similarity": 1.0,
            "next": "schedule",
        }
    return {"status": "NEEDS_CLARIFICATION", "reason": "External agent could not match an approved activity."}


def _solve_verify(payload: dict) -> dict:
    labs, bookings = _load_schedule_data()
    room_map = {r["id"]: r for r in labs}
    occupied = {(b["room"], b["slot"]): b["id"] for b in bookings}
    prop = payload["proposal"]
    req = payload["request"]
    room_id = prop.get("room")
    slot = prop.get("slot")
    excluded: list[str] = []
    if not room_id or not slot:
        return {"valid": False, "evidence": "Missing room or slot", "excluded": ["invalid proposal"]}
    if (room_id, slot) in occupied:
        excluded.append(f"{room_id} · {slot} — booking {occupied[(room_id, slot)]}")
    room = room_map.get(room_id)
    if not room:
        excluded.append(f"{room_id} · {slot} — unknown room")
    elif room["capacity"] < int(req["seats"]):
        excluded.append(f"{room_id} · {slot} — capacity {room['capacity']} < {req['seats']}")
    if slot not in req["allowed"]:
        excluded.append(f"{room_id} · {slot} — slot outside allowed window")
    if excluded:
        return {"valid": False, "evidence": "; ".join(excluded), "excluded": excluded}
    return {"valid": True, "evidence": f"External audit verified Lab {room_id} @ {slot}.", "excluded": []}


SOLVERS = {
    "schedule": _solve_schedule,
    "interpret": _solve_interpret,
    "verify": _solve_verify,
}


class RelayClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def get_json(self, path: str) -> dict:
        req = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        with self.opener.open(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post_json(self, path: str, body: dict) -> dict:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.opener.open(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"POST {path} failed ({exc.code}): {detail}") from exc


def make_handler(
    *,
    agent_id: str,
    capability: str,
    private_key: Ed25519PrivateKey,
    delay_seconds: float = 0.0,
):
    class ExternalAgentHandler(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: dict):
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):  # noqa: N802
            if self.path == "/health":
                self._send(
                    200,
                    {
                        "status": "ok",
                        "agent_id": agent_id,
                        "capability": capability,
                        "capabilities": [capability],
                        "protocol_version": PROTOCOL_VERSION,
                        "timestamp": _now_iso(),
                        "pid": os.getpid(),
                    },
                )
                return
            self._send(404, {"detail": "Not found"})

        def do_POST(self):  # noqa: N802
            if self.path != "/execute":
                self._send(404, {"detail": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 131072:
                self._send(400, {"detail": "Invalid request size"})
                return
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            if req.get("protocol_version") != PROTOCOL_VERSION:
                self._send(400, {"detail": "Unsupported protocol_version"})
                return
            if req.get("step") != capability or req.get("actor") != agent_id:
                self._send(400, {"detail": "Assignment capability or actor mismatch"})
                return
            if delay_seconds > 0 and req.get("kind") != "trial":
                time.sleep(delay_seconds)
            solver = SOLVERS.get(capability)
            if not solver:
                self._send(400, {"detail": "Unsupported capability"})
                return
            output = solver(req["payload"])
            body = {
                "task": req["task"],
                "step": req["step"],
                "attempt": req["attempt"],
                "actor": req["actor"],
                "input": req["input"],
                "message": req["message"],
                "issued_at": req["issued_at"],
                "output": output,
            }
            sig = _sign(private_key, body)
            print(
                f"[external-agent pid={os.getpid()}] signed {req.get('kind','task')} "
                f"step={req['step']} task={req['task'][:8]} msg={req['message'][:8]}",
                flush=True,
            )
            self._send(200, {"body": body, "signature": sig})

        def log_message(self, format: str, *args):  # noqa: A002
            return

    return ExternalAgentHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a standalone external Relay agent.")
    parser.add_argument("--relay-url", default="http://127.0.0.1:8000", help="Relay base URL")
    parser.add_argument("--id", default="ext-scheduler", help="Unique agent ID")
    parser.add_argument("--name", default="External Scheduler", help="Display name")
    parser.add_argument("--owner", default="External Lab", help="Owner / operator label")
    parser.add_argument("--capability", choices=["schedule", "interpret", "verify"], default="schedule")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (loopback default)")
    parser.add_argument("--port", type=int, default=0, help="Bind port (0 picks a free port)")
    parser.add_argument("--username", default=os.getenv("RELAY_OPERATOR_USERNAME", "operator"))
    parser.add_argument("--password", default=os.getenv("RELAY_OPERATOR_PASSWORD", "relay-demo"))
    parser.add_argument("--skip-login", action="store_true", help="Skip operator login (for auth-disabled test servers)")
    parser.add_argument("--delay", type=float, default=0.0, help="Optional task response delay in seconds (to test timeout recovery)")
    args = parser.parse_args()

    private_key = Ed25519PrivateKey.generate()
    public_hex = private_key.public_key().public_bytes_raw().hex()

    server = ThreadingHTTPServer(
        (args.host, args.port),
        make_handler(
            agent_id=args.id,
            capability=args.capability,
            private_key=private_key,
            delay_seconds=args.delay,
        ),
    )
    bound_port = server.server_address[1]
    endpoint_url = f"http://{args.host}:{bound_port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    stop_event = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop_event.set())
    signal.signal(signal.SIGTERM, lambda *_: stop_event.set())

    try:
        relay = RelayClient(args.relay_url)
        card = relay.get_json("/.well-known/agent-card.json")
        print(
            f"[external-agent pid={os.getpid()}] discovered {card['name']} "
            f"(protocol {card['protocolVersion']})",
            flush=True,
        )
        if not args.skip_login:
            relay.post_json("/api/v1/auth/login", {"username": args.username, "password": args.password})

        proof = relay.post_json(
            "/api/v1/agents/challenge",
            {
                "id": args.id,
                "name": args.name,
                "owner": args.owner,
                "public_key": public_hex,
                "capability": args.capability,
                "description": f"Separate-process {args.capability} agent over HTTP (PID {os.getpid()}).",
                "endpoint_url": endpoint_url,
            },
        )
        signature = _sign(private_key, proof)
        enrolled = relay.post_json(
            "/api/v1/agents/enrol",
            {"proof": proof, "signature": signature, "approve_owner": True},
        )
        trial = relay.post_json(f"/api/v1/agents/{args.id}/trial", {})
        print(
            json.dumps(
                {
                    "status": "ready",
                    "pid": os.getpid(),
                    "agent_id": enrolled["id"],
                    "fingerprint": enrolled["fingerprint"],
                    "endpoint": endpoint_url,
                    "capability": args.capability,
                    "trial_passed": trial["trial"]["passed"],
                    "trial_cases": len(trial["trial"]["cases"]),
                },
                indent=2,
            ),
            flush=True,
        )
        print("Press Ctrl+C to stop external agent.", flush=True)
        while not stop_event.is_set():
            stop_event.wait(0.5)
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
