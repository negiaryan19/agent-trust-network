"""Challenge-response agent registration using Ed25519 proof of possession."""

import secrets
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from ..core.policy import TOOLS
from .key_manager import KeyManager
from .signatures import digest, sign, valid

DESCRIPTIONS = {
    "interpret": "Understands activities and requests the next capability.",
    "schedule": "Searches approved rooms and creates signed schedule proposals.",
    "verify": "Independently checks proposals against approved records.",
    "review": "Provides signed evidence comments for completed work.",
}


class Registry:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.keys = KeyManager(self.home)
        self.pending: dict[str, str] = {}

    def key(self, agent_id: str):
        return self.keys.key(agent_id)

    def challenge(self, profile: dict) -> dict:
        nonce = secrets.token_hex(20)
        self.pending[nonce] = digest(profile)
        return {"purpose": "enrol", "nonce": nonce, "profile": profile}

    def enrol(self, agents: dict, proof: dict, signature: str):
        if (
            not isinstance(proof, dict)
            or not isinstance(proof.get("profile"), dict)
            or not isinstance(proof.get("nonce"), str)
            or proof.get("purpose") != "enrol"
            or not isinstance(proof["profile"].get("id"), str)
            or not isinstance(proof["profile"].get("public"), str)
        ):
            raise ValueError("Malformed enrolment proof")
        profile = proof["profile"]
        uid = profile["id"]
        if (
            self.pending.pop(proof["nonce"], None) != digest(profile)
            or proof["purpose"] != "enrol"
        ):
            raise ValueError("Expired or altered challenge")
        if uid in agents:
            raise ValueError("ID already bound")
        if not valid(profile["public"], proof, signature):
            raise ValueError("Invalid proof of possession")
        agents[uid] = {
            **profile,
            "approved": False,
            "quarantined": False,
            "online": True,
            "fingerprint": digest(profile["public"])[:14],
            "enrolment": {"body": deepcopy(proof), "signature": signature},
        }

    def register(
        self,
        agents: dict,
        uid: str,
        name: str,
        owner: str,
        skill: str,
        score: int,
        handler: str,
        description: str | None = None,
        synthetic_seed: bool = True,
    ):
        key = self.key(uid)
        profile = {
            "id": uid,
            "name": name,
            "owner": owner,
            "handler": handler,
            "endpoint": "local://" + uid,
            "public": key.public_key().public_bytes_raw().hex(),
            "skill": skill,
            "capabilities": [skill, "review"] if skill != "review" else ["review"],
            "permissions": list(dict.fromkeys([TOOLS[skill], "comment"])),
            "scores": {skill: score},
            "description": description or DESCRIPTIONS[skill],
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "synthetic_seed": synthetic_seed,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "verification_history": [],
            "security_events": [],
        }
        if skill != "review":
            profile["scores"]["review"] = 60
        proof = self.challenge(profile)
        self.enrol(agents, proof, sign(key, proof))
        # Simulated local operator approval for the owner-to-agent binding.
        agents[uid]["approved"] = True
