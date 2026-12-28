"""Strict HTTP protocol client and security validator for external AI agents."""

from __future__ import annotations

import ipaddress
import json
import os
import socket
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import httpx

from ..services.event_service import uid
from .signatures import digest, valid

PROTOCOL_VERSION = "1.0"
DEFAULT_ALLOWED_HOSTS = ("127.0.0.1", "localhost")
FORBIDDEN_OUTPUT_KEYS = frozenset(
    {
        "command",
        "cmd",
        "shell",
        "exec",
        "eval",
        "code",
        "script",
        "tool",
        "tools",
        "url",
        "endpoint",
        "callback",
    }
)
ALLOWED_ENVELOPE_KEYS = frozenset({"body", "signature"})
ALLOWED_BODY_KEYS = frozenset(
    {"task", "step", "attempt", "actor", "input", "message", "issued_at", "output"}
)


class ExternalAgentError(Exception):
    """Raised when an external agent fails validation, health, trial, or execution."""

    def __init__(self, message: str, *, code: str = "external_error"):
        super().__init__(message)
        self.code = code


def allowed_external_hosts() -> tuple[str, ...]:
    raw = os.getenv("RELAY_EXTERNAL_ALLOWED_HOSTS", "")
    if not raw.strip():
        return DEFAULT_ALLOWED_HOSTS
    hosts = [h.strip().lower() for h in raw.split(",") if h.strip()]
    return tuple(dict.fromkeys(hosts)) or DEFAULT_ALLOWED_HOSTS


def external_timeout_seconds() -> float:
    raw = os.getenv("RELAY_EXTERNAL_TIMEOUT_SECONDS", "3.0")
    try:
        val = float(raw)
    except ValueError:
        val = 3.0
    return max(0.2, min(15.0, val))


def external_max_response_bytes() -> int:
    raw = os.getenv("RELAY_EXTERNAL_MAX_RESPONSE_BYTES", "65536")
    try:
        val = int(raw)
    except ValueError:
        val = 65536
    return max(1024, min(262144, val))


def external_timestamp_window_seconds() -> int:
    raw = os.getenv("RELAY_EXTERNAL_TIMESTAMP_WINDOW_SECONDS", "300")
    try:
        val = int(raw)
    except ValueError:
        val = 300
    return max(30, min(900, val))


def _is_forbidden_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return bool(ip.is_unspecified or ip.is_link_local or ip.is_multicast or ip.is_reserved)


def validate_endpoint_url(raw_url: str) -> str:
    """Enforce strict scheme, explicit allowlist, SSRF protections, and clean path."""
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise ExternalAgentError("External endpoint URL is required.", code="invalid_endpoint")
    if len(raw_url) > 256:
        raise ExternalAgentError("External endpoint URL exceeds 256 characters.", code="invalid_endpoint")
    parts = urlsplit(raw_url.strip())
    if parts.scheme not in ("http", "https"):
        raise ExternalAgentError("External endpoint must use http or https.", code="invalid_endpoint")
    if parts.username or parts.password:
        raise ExternalAgentError("Credentials are not allowed in external endpoint URLs.", code="invalid_endpoint")
    if parts.query or parts.fragment:
        raise ExternalAgentError("Query strings and fragments are not allowed in external endpoint URLs.", code="invalid_endpoint")
    host = (parts.hostname or "").lower()
    if not host:
        raise ExternalAgentError("External endpoint host is missing.", code="invalid_endpoint")
    if "\\" in parts.path or ".." in parts.path.split("/"):
        raise ExternalAgentError("Invalid path segments in external endpoint URL.", code="invalid_endpoint")
    try:
        port = parts.port
    except ValueError as exc:
        raise ExternalAgentError("Invalid port in external endpoint URL.", code="invalid_endpoint") from exc
    if port is not None and not (1 <= port <= 65535):
        raise ExternalAgentError("External endpoint port must be between 1 and 65535.", code="invalid_endpoint")

    allowlist = allowed_external_hosts()
    if host not in allowlist:
        raise ExternalAgentError(
            f"External host '{host}' is not in RELAY_EXTERNAL_ALLOWED_HOSTS ({', '.join(allowlist)}).",
            code="host_not_allowed",
        )

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is not None:
        if _is_forbidden_ip(ip):
            raise ExternalAgentError(
                f"External endpoint IP '{host}' is forbidden.", code="ssrf_blocked"
            )
    else:
        try:
            infos = socket.getaddrinfo(host, port or (443 if parts.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ExternalAgentError(
                f"External host '{host}' could not be resolved.", code="dns_failed"
            ) from exc
        if not infos:
            raise ExternalAgentError(f"External host '{host}' resolved to no addresses.", code="dns_failed")
        for info in infos:
            resolved_ip = ipaddress.ip_address(info[4][0])
            if _is_forbidden_ip(resolved_ip):
                raise ExternalAgentError(
                    f"External host '{host}' resolved to a forbidden address.", code="ssrf_blocked"
                )
            if not resolved_ip.is_loopback and str(resolved_ip).lower() not in allowlist:
                # Non-loopback hostnames must explicitly match an allowlisted host/IP; block unexpected metadata/private ranges.
                if resolved_ip.is_private:
                    raise ExternalAgentError(
                        f"External host '{host}' resolved to a private non-loopback address.",
                        code="ssrf_blocked",
                    )

    host_fmt = f"[{host}]" if ":" in host else host
    netloc = f"{host_fmt}:{port}" if port is not None else host_fmt
    clean_path = parts.path.rstrip("/")
    return f"{parts.scheme}://{netloc}{clean_path}"


def _parse_iso_utc(raw: object, label: str) -> datetime:
    if not isinstance(raw, str) or len(raw) > 64:
        raise ExternalAgentError(f"Missing or invalid {label} timestamp.", code="invalid_timestamp")
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ExternalAgentError(f"Malformed {label} timestamp.", code="invalid_timestamp") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _check_timestamp_fresh(dt: datetime, label: str, *, reference: datetime | None = None) -> None:
    now = reference or datetime.now(UTC)
    window = external_timestamp_window_seconds()
    if abs((now - dt).total_seconds()) > window:
        raise ExternalAgentError(
            f"{label} timestamp is outside the ±{window}s replay window.",
            code="timestamp_expired",
        )


def _read_bounded_json(resp: httpx.Response) -> dict:
    content_type = resp.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise ExternalAgentError(
            f"Expected application/json response, got '{content_type or 'missing'}'.",
            code="invalid_content_type",
        )
    max_bytes = external_max_response_bytes()
    chunks = bytearray()
    for chunk in resp.iter_bytes():
        chunks.extend(chunk)
        if len(chunks) > max_bytes:
            raise ExternalAgentError(
                f"External agent response exceeded {max_bytes} bytes.",
                code="response_too_large",
            )
    try:
        data = json.loads(chunks.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExternalAgentError("External agent returned malformed JSON.", code="invalid_json") from exc
    if not isinstance(data, dict):
        raise ExternalAgentError("External agent response must be a JSON object.", code="invalid_schema")
    return data


def _request_json(method: str, url: str, body: dict | None = None) -> dict:
    timeout = external_timeout_seconds()
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
            with client.stream(method, url, json=body) as resp:
                if 300 <= resp.status_code < 400:
                    raise ExternalAgentError(
                        "Redirects from external agents are disallowed.", code="redirect_blocked"
                    )
                if resp.status_code >= 400:
                    raise ExternalAgentError(
                        f"External agent returned HTTP {resp.status_code}.",
                        code="http_error",
                    )
                return _read_bounded_json(resp)
    except httpx.TimeoutException as exc:
        raise ExternalAgentError(
            f"External agent timed out after {timeout:.1f}s.", code="timeout"
        ) from exc
    except httpx.RequestError as exc:
        raise ExternalAgentError(
            f"External agent connection failed: {type(exc).__name__}.",
            code="connection_error",
        ) from exc


def _check_no_forbidden_keys(obj: object) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str) or k.lower() in FORBIDDEN_OUTPUT_KEYS:
                raise ExternalAgentError(
                    f"Forbidden remote field '{k}' rejected (commands/tools are disallowed).",
                    code="forbidden_field",
                )
            _check_no_forbidden_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            _check_no_forbidden_keys(item)


def check_external_health(endpoint_url: str, *, expected_agent_id: str, expected_capability: str) -> dict:
    base = validate_endpoint_url(endpoint_url)
    data = _request_json("GET", f"{base}/health")
    if data.get("status") != "ok":
        raise ExternalAgentError("External agent health status is not 'ok'.", code="unhealthy")
    if data.get("agent_id") != expected_agent_id:
        raise ExternalAgentError("External agent health returned mismatched agent_id.", code="identity_mismatch")
    caps = data.get("capabilities")
    cap_ok = data.get("capability") == expected_capability or (
        isinstance(caps, list) and expected_capability in caps
    )
    if not cap_ok:
        raise ExternalAgentError("External agent health capability does not match registration.", code="capability_mismatch")
    if data.get("protocol_version") != PROTOCOL_VERSION:
        raise ExternalAgentError(
            f"Unsupported external protocol version (expected {PROTOCOL_VERSION}).",
            code="protocol_mismatch",
        )
    ts = _parse_iso_utc(data.get("timestamp"), "health")
    _check_timestamp_fresh(ts, "health")
    return {
        "status": "ok",
        "agent_id": expected_agent_id,
        "capability": expected_capability,
        "protocol_version": PROTOCOL_VERSION,
        "checked_at": datetime.now(UTC).isoformat(timespec="milliseconds"),
    }


def _validate_envelope_structure(envelope: dict, expected: dict, public_key: str) -> dict:
    if set(envelope.keys()) != ALLOWED_ENVELOPE_KEYS:
        raise ExternalAgentError(
            "External response must contain only 'body' and 'signature'.",
            code="invalid_schema",
        )
    body = envelope.get("body")
    sig = envelope.get("signature")
    if not isinstance(body, dict) or not isinstance(sig, str) or len(sig) > 200:
        raise ExternalAgentError("Malformed external signed envelope.", code="invalid_schema")
    if set(body.keys()) != ALLOWED_BODY_KEYS:
        raise ExternalAgentError(
            "External envelope body has unexpected or missing fields.",
            code="invalid_schema",
        )
    _check_no_forbidden_keys(body.get("output"))
    issued_at = _parse_iso_utc(body.get("issued_at"), "envelope issued_at")
    _check_timestamp_fresh(issued_at, "envelope issued_at")
    for k in ("task", "step", "attempt", "actor", "input", "message", "issued_at"):
        if body.get(k) != expected.get(k):
            raise ExternalAgentError(
                f"External envelope field '{k}' does not match assignment.",
                code="assignment_mismatch",
            )
    if not valid(public_key, body, sig):
        raise ExternalAgentError(
            "External agent signature verification failed.",
            code="invalid_signature",
        )
    return envelope


def invoke_external_agent(
    endpoint_url: str,
    public_key: str,
    assignment: dict,
    payload: dict,
    *,
    kind: str = "task",
) -> dict:
    """Send an assignment to a separate-process agent and validate its signed response."""
    base = validate_endpoint_url(endpoint_url)
    issued = _parse_iso_utc(assignment["issued_at"], "assignment issued_at")
    expires = (issued + timedelta(seconds=external_timestamp_window_seconds())).isoformat(
        timespec="milliseconds"
    )
    request_body = {
        "protocol_version": PROTOCOL_VERSION,
        "kind": kind,
        **assignment,
        "expires_at": expires,
        "payload": payload,
    }
    raw = _request_json("POST", f"{base}/execute", body=request_body)
    return _validate_envelope_structure(raw, assignment, public_key)


def make_external_assignment(
    *,
    task_id: str,
    step: str,
    attempt: int,
    actor: str,
    payload: dict,
) -> dict:
    return {
        "task": task_id,
        "step": step,
        "attempt": attempt,
        "actor": actor,
        "input": digest(payload),
        "message": uid(),
        "issued_at": datetime.now(UTC).isoformat(timespec="milliseconds"),
    }


def run_capability_trial(agent: dict) -> dict:
    """Run health check + deterministic signed capability trials for an external agent."""
    endpoint = agent.get("external_endpoint")
    if not endpoint:
        raise ExternalAgentError("Agent has no external HTTP endpoint configured.", code="no_endpoint")
    aid = agent["id"]
    cap = agent["skill"]
    health = check_external_health(endpoint, expected_agent_id=aid, expected_capability=cap)

    cases_run = []
    if cap == "schedule":
        trial_specs = [
            (
                "rank_smallest_earliest",
                {"activity": "robotics", "seats": 30, "allowed": ["09:00", "10:00"], "requires": ["robot_kits"]},
                lambda out: out.get("room") == "B" and out.get("slot") == "09:00" and out.get("next") == "verify",
            ),
            (
                "reject_over_capacity",
                {"activity": "robotics", "seats": 33, "allowed": ["09:00", "10:00"], "requires": ["robot_kits"]},
                lambda out: out.get("status") == "NO_FIT" and "room" not in out and out.get("next") == "verify",
            ),
        ]
    elif cap == "interpret":
        trial_specs = [
            (
                "match_robotics",
                {"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"]},
                lambda out: out.get("activity") == "robotics" and out.get("requires") == ["robot_kits"] and out.get("next") == "schedule",
            ),
        ]
    elif cap == "verify":
        trial_specs = [
            (
                "catch_booking_conflict",
                {
                    "request": {"text": "robotics workshop", "seats": 30, "allowed": ["09:00", "10:00"]},
                    "proposal": {"room": "A", "slot": "09:00", "next": "verify"},
                },
                lambda out: out.get("valid") is False and isinstance(out.get("excluded"), list),
            ),
        ]
    else:
        trial_specs = []

    for label, payload, predicate in trial_specs:
        assignment = make_external_assignment(
            task_id=f"trial-{uid()[:8]}",
            step=cap,
            attempt=1,
            actor=aid,
            payload=payload,
        )
        env = invoke_external_agent(
            endpoint,
            agent["public"],
            assignment,
            payload,
            kind="trial",
        )
        out = env["body"]["output"]
        if not isinstance(out, dict) or not predicate(out):
            raise ExternalAgentError(
                f"Capability trial '{label}' produced an incorrect output for '{cap}'.",
                code="trial_failed",
            )
        cases_run.append(
            {
                "case": label,
                "passed": True,
                "message_id": env["body"]["message"],
                "signature_prefix": env["signature"][:16],
            }
        )

    return {
        "passed": True,
        "capability": cap,
        "health": health,
        "cases": cases_run,
        "checked_at": datetime.now(UTC).isoformat(timespec="milliseconds"),
    }
