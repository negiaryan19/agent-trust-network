"""Local Ed25519 private key store (0600 files, SHA-256 hashed filenames)."""

import os
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .signatures import digest


NETWORK_KEY_ID = "__relay_network__"


class KeyManager:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)

    def key(self, agent_id: str) -> Ed25519PrivateKey:
        # Never use an untrusted agent ID directly as a filename.
        path = self.home / (digest(agent_id) + ".key")
        if not path.exists():
            raw = Ed25519PrivateKey.generate().private_bytes_raw()
            with os.fdopen(
                os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
            ) as f:
                f.write(raw)
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())

    def network_key(self) -> Ed25519PrivateKey:
        return self.key(NETWORK_KEY_ID)

    def network_identity(self) -> dict:
        pub_hex = self.network_key().public_key().public_bytes_raw().hex()
        return {
            "id": "relay-network",
            "algorithm": "Ed25519",
            "public_key": pub_hex,
            "fingerprint": digest(pub_hex)[:14],
        }
