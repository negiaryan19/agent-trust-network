"""Deterministic JSON encoding, SHA-256 digests, and Ed25519 signatures."""

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def encode(obj) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(obj) -> str:
    return hashlib.sha256(encode(obj)).hexdigest()


def sign(key, body) -> str:
    return base64.b64encode(key.sign(encode(body))).decode()


def valid(public_hex: str, body, signature: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)).verify(
            base64.b64decode(signature, validate=True), encode(body)
        )
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False
