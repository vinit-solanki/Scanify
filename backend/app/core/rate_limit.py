"""In-process sliding-window rate limiter.

Free-tier hosting runs a single instance, so an in-memory limiter is accurate and costs
nothing. Swap ``RateLimiter`` for a shared-store implementation if you ever scale out.
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.errors import RateLimitedError


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()
        self._last_sweep = time.monotonic()

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        async with self._lock:
            bucket = self._hits[key]
            cutoff = now - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                raise RateLimitedError(
                    f"Too many requests. Please try again in {retry_after} seconds.", retry_after=retry_after
                )
            bucket.append(now)
            if now - self._last_sweep > 300:
                self._sweep(now)

    def _sweep(self, now: float) -> None:
        # Drop idle buckets so memory stays bounded. Windows here are at most an hour.
        stale = [k for k, b in self._hits.items() if not b or b[-1] < now - 3600]
        for k in stale:
            del self._hits[k]
        self._last_sweep = now

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Best-effort client IP that a caller cannot spoof.

    Each trusted proxy appends the address it saw to X-Forwarded-For, so with N proxies in
    front of us (Render = 1; Vercel rewrite -> Render = 2) the client is the N-th entry from
    the right. Anything further left was supplied by the client and is ignored.
    """
    from app.core.config import get_settings

    hops = get_settings().forwarded_proxy_hops
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if hops > 0 and forwarded:
        return forwarded[-min(hops, len(forwarded))]
    return request.client.host if request.client else "unknown"
