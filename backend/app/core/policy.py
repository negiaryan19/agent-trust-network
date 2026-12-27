"""Editable policy constants for Relay.

Change MIN_SCORE, REWARD, PENALTY, or MAX_RETRIES here to rehearse live policy
changes during a demonstration or technical interview.
"""

import json

from ..config import DATA_DIR

MIN_SCORE = 60
REWARD = 5
PENALTY = 30
MAX_RETRIES = 1

# Optional AI-Enhanced mode guardrails (disabled unless configured via env vars)
AI_TIMEOUT_SECONDS = 5.0
AI_MAX_RETRIES = 1

# Neutral request words ignored by Scout/Auditor TF-IDF lexical retrieval
STOP_WORDS = [
    "workshop",
    "arrange",
    "require",
    "available",
    "laboratory",
    "lab",
    "students",
    "student",
    "seats",
    "monday",
    "between",
    "please",
    "need",
    "equipment",
]

RANKING_POLICY = (
    "One slot per workshop. Require capacity and all requested equipment. "
    "Exclude existing bookings. Choose earliest allowed slot, then smallest "
    "sufficient room, then room ID ascending. Return NO_FIT if none."
)

TOOLS = {
    "interpret": "read_catalogue",
    "schedule": "read_calendar",
    "verify": "audit_proposal",
    "review": "comment",
}

CAPABILITIES = list(TOOLS.keys())


def _load_seed_tuples() -> list[tuple]:
    rows = json.loads((DATA_DIR / "agents.json").read_text())
    return [
        (r["id"], r["name"], r["owner"], r["skill"], r["initial_score"], r["handler"], r.get("description"))
        for r in rows
    ]


# Synthetic initial agent profiles loaded from data/agents.json
SEEDS = _load_seed_tuples()
