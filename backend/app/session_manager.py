"""Signed per-visitor isolated guest demo sessions with expiry and cleanup."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from .database import Store

GUEST_COOKIE = "relay_guest"
GUEST_ID_RE = re.compile(r"^[0-9a-f]{24}$")


def guest_ttl_seconds() -> int:
    raw = os.getenv("RELAY_GUEST_TTL_SECONDS", "3600")
    try:
        return max(60, min(86400, int(raw)))
    except ValueError:
        return 3600


def max_guest_sessions() -> int:
    raw = os.getenv("RELAY_MAX_GUEST_SESSIONS", "50")
    try:
        return max(1, min(500, int(raw)))
    except ValueError:
        return 50


def public_demo_enabled() -> bool:
    return os.getenv("RELAY_PUBLIC_DEMO_MODE", "false").strip().lower() in (
        "1",
        "true",
        "yes",
    )


class GuestSessionManager:
    """Manages HMAC-signed guest demo cookies mapped to isolated SQLite Stores."""

    def __init__(self, base_home: Path):
        self.base_home = Path(base_home) / "guests"
        secret_env = os.getenv("RELAY_SESSION_SECRET", "").strip()
        self._secret = (
            secret_env.encode("utf-8") if secret_env else secrets.token_bytes(32)
        )
        self._stores: dict[str, tuple[Store, float]] = {}

    def _sign(self, guest_id: str) -> str:
        return hmac.new(self._secret, guest_id.encode("ascii"), hashlib.sha256).hexdigest()

    def make_cookie(self, guest_id: str) -> str:
        return f"{guest_id}.{self._sign(guest_id)}"

    def verify_cookie(self, raw: str | None) -> str | None:
        if not raw or "." not in raw:
            return None
        guest_id, sig = raw.split(".", 1)
        if not GUEST_ID_RE.match(guest_id):
            return None
        if not hmac.compare_digest(sig.encode("utf-8"), self._sign(guest_id).encode("utf-8")):
            return None
        return guest_id

    def cleanup_expired(self) -> int:
        now = time.time()
        expired = [gid for gid, (_, exp) in self._stores.items() if exp <= now]
        for gid in expired:
            self._stores.pop(gid, None)
            gdir = self.base_home / gid
            if gdir.exists():
                shutil.rmtree(gdir, ignore_errors=True)
        return len(expired)

    def create(self) -> tuple[str, Store]:
        self.cleanup_expired()
        if len(self._stores) >= max_guest_sessions():
            # Evict oldest session cleanly if capacity reached.
            oldest = min(self._stores.items(), key=lambda item: item[1][1])[0]
            self._stores.pop(oldest, None)
            shutil.rmtree(self.base_home / oldest, ignore_errors=True)
        gid = secrets.token_hex(12)
        store = Store(self.base_home / gid)
        self._stores[gid] = (store, time.time() + guest_ttl_seconds())
        return gid, store

    def get(self, raw_cookie: str | None) -> tuple[str, Store] | None:
        self.cleanup_expired()
        gid = self.verify_cookie(raw_cookie)
        if not gid:
            return None
        entry = self._stores.get(gid)
        if not entry:
            return None
        store, exp = entry
        if exp <= time.time():
            self._stores.pop(gid, None)
            shutil.rmtree(self.base_home / gid, ignore_errors=True)
            return None
        # Refresh sliding TTL on valid activity.
        self._stores[gid] = (store, time.time() + guest_ttl_seconds())
        return gid, store

    def destroy(self, raw_cookie: str | None) -> bool:
        gid = self.verify_cookie(raw_cookie)
        if not gid:
            return False
        existed = self._stores.pop(gid, None) is not None
        gdir = self.base_home / gid
        if gdir.exists():
            shutil.rmtree(gdir, ignore_errors=True)
        return existed

    def active_count(self) -> int:
        self.cleanup_expired()
        return len(self._stores)
