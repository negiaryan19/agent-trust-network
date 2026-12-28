"""Agent discovery metadata for Relay's custom HTTP protocol (not full A2A)."""

from fastapi import APIRouter, Request

from ..core.policy import CAPABILITIES, TOOLS
from ..identity.external_client import (
    PROTOCOL_VERSION,
    allowed_external_hosts,
    external_max_response_bytes,
    external_timeout_seconds,
    external_timestamp_window_seconds,
)

router = APIRouter(tags=["a2a discovery"])

SKILL_META = {
    "interpret": (
        "Requirement Interpretation",
        "Parses workshop requests against the synthetic activity catalogue using TF-IDF cosine similarity (or optional validated LLM).",
        ["nlp", "requirements", "discovery"],
    ),
    "schedule": (
        "Resource Scheduling",
        "Ranks eligible synthetic laboratories by earliest allowed slot, smallest sufficient capacity, and room ID while excluding bookings.",
        ["scheduling", "optimization", "constraints"],
    ),
    "verify": (
        "Independent Verification",
        "Audits schedule proposals independently against capacity, equipment, time slots, and booking conflicts.",
        ["audit", "verification", "trust"],
    ),
    "review": (
        "Participant Evidence Review",
        "Submits signed evidence-only reviews for completed artifacts (zero direct reputation gain).",
        ["reviews", "evidence"],
    ),
}


@router.get("/.well-known/agent-card.json")
async def a2a_agent_card(request: Request):
    host = request.headers.get("host", "127.0.0.1:8000")
    scheme = request.url.scheme if request.url.scheme in ("http", "https") else "http"
    base_url = f"{scheme}://{host}"
    return {
        "name": "Relay Agent Trust Network",
        "description": (
            "Trust infrastructure for teams of AI agents with Ed25519 challenge-response "
            "identities, capability trials, signed handoffs, independent auditing, "
            "automatic recovery, and human-in-the-loop control."
        ),
        "url": base_url,
        "version": "2.0.0",
        "protocolVersion": f"relay-http-{PROTOCOL_VERSION}",
        "a2aCompatible": False,
        "protocolNote": "A2A-inspired discovery only; execution uses Relay HTTP, not A2A message/send or tasks/get.",
        "provider": {
            "organization": "Relay (Local Synthetic Demo)",
            "url": base_url,
        },
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json"],
        "authentication": {
            "schemes": ["ed25519-challenge-response"],
            "enrolmentEndpoints": {
                "challenge": "/api/v1/agents/challenge",
                "enrol": "/api/v1/agents/enrol",
                "trial": "/api/v1/agents/{agent_id}/trial",
                "health": "/api/v1/agents/{agent_id}/health",
            },
        },
        "skills": [
            {
                "id": cap,
                "name": SKILL_META[cap][0],
                "description": f"{SKILL_META[cap][1]} Required permission: {TOOLS[cap]}.",
                "tags": SKILL_META[cap][2],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            }
            for cap in CAPABILITIES
        ],
        "relayProtocol": {
            "version": PROTOCOL_VERSION,
            "identityAlgorithm": "Ed25519",
            "networkFingerprint": request.state.db.registry.keys.network_identity()["fingerprint"],
            "signatureEncoding": "base64(canonical-json)",
            "allowedExternalHosts": list(allowed_external_hosts()),
            "timeoutSeconds": external_timeout_seconds(),
            "maxResponseBytes": external_max_response_bytes(),
            "timestampWindowSeconds": external_timestamp_window_seconds(),
            "syntheticDataOnly": True,
            "arbitraryCommandsAllowed": False,
        },
    }
