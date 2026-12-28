"""Reusable sliding-window per-client rate limiter (stdlib, in-memory)."""

from __future__ import annotations

import time
from collections import defaultdict


class RateLimiter:
    def __init__(self, *, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        kept = [t for t in self._hits.get(key, ()) if t > cutoff]
        if len(kept) >= self.max_requests:
            self._hits[key] = kept
            retry = max(1, int(self.window_seconds - (now - kept[0])) + 1)
            return False, retry
        kept.append(now)
        self._hits[key] = kept
        return True, 0
