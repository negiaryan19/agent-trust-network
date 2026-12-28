"""Local operator authentication with short-lived, server-side sessions."""

import hashlib
import os
import secrets
import time

SESSION_COOKIE = "relay_session"
SESSION_SECONDS = 8 * 60 * 60


class AuthManager:
    def __init__(self, enabled: bool = True):
        configured_user = os.getenv("RELAY_OPERATOR_USERNAME", "").strip()
        configured_password = os.getenv("RELAY_OPERATOR_PASSWORD", "")
        self.enabled = enabled
        self.username = configured_user or "operator"
        self._password = configured_password or "relay-demo"
        self.demo_mode = not configured_user and not configured_password
        self._sessions: dict[str, float] = {}
        self._failed_logins: dict[str, list[float]] = {}
        self.max_failed_attempts = 10
        self.lockout_window_seconds = 60

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def verify_credentials(self, username: str, password: str) -> bool:
        return secrets.compare_digest(
            username.encode("utf-8"), self.username.encode("utf-8")
        ) and secrets.compare_digest(
            password.encode("utf-8"), self._password.encode("utf-8")
        )

    def _prune_failures(self, key: str, now: float) -> list[float]:
        cutoff = now - self.lockout_window_seconds
        kept = [ts for ts in self._failed_logins.get(key, []) if ts > cutoff]
        if kept:
            self._failed_logins[key] = kept
        else:
            self._failed_logins.pop(key, None)
        return kept

    def is_rate_limited(self, client_key: str) -> bool:
        return len(self._prune_failures(client_key, time.time())) >= self.max_failed_attempts

    def record_login_failure(self, client_key: str) -> None:
        now = time.time()
        attempts = self._prune_failures(client_key, now)
        attempts.append(now)
        self._failed_logins[client_key] = attempts

    def clear_login_failures(self, client_key: str) -> None:
        self._failed_logins.pop(client_key, None)

    def create_session(self) -> str:
        self._discard_expired()
        token = secrets.token_urlsafe(32)
        self._sessions[self._hash(token)] = time.time() + SESSION_SECONDS
        return token

    def is_authenticated(self, token: str | None) -> bool:
        if not self.enabled:
            return True
        if not token:
            return False
        expires = self._sessions.get(self._hash(token))
        if expires is None:
            return False
        if expires <= time.time():
            self._sessions.pop(self._hash(token), None)
            return False
        return True

    def revoke(self, token: str | None) -> None:
        if token:
            self._sessions.pop(self._hash(token), None)

    def _discard_expired(self) -> None:
        now = time.time()
        self._sessions = {
            token_hash: expiry
            for token_hash, expiry in self._sessions.items()
            if expiry > now
        }

    def public_status(self, authenticated: bool) -> dict:
        return {
            "enabled": self.enabled,
            "authenticated": authenticated or not self.enabled,
            "username": self.username if self.enabled else None,
            "demo_mode": self.enabled and self.demo_mode,
            "session_hours": SESSION_SECONDS // 3600,
        }
