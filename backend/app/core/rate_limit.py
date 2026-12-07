"""Small, dependency-free fixed-window rate limiter.

The application already has Redis for background jobs, but authentication must
keep working when Redis is unavailable. This limiter is process-local, which is
sufficient for the supported single-process dev deployment. Behind a
multi-worker deployment, put a shared limiter (Redis) in front of the API.
"""

import asyncio
import time
from collections import defaultdict

from app.core.config import settings


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int, message: str = "Too many requests. Please try again later.") -> None:
        super().__init__(message)
        self.retry_after = max(1, retry_after)
        self.message = message


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def hit(self, key: str, limit: int, window_seconds: int) -> None:
        """Record a hit and raise RateLimitExceeded when the window is full."""
        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._lock:
            hits = [stamp for stamp in self._hits[key] if stamp > cutoff]
            if len(hits) >= limit:
                retry_after = int(window_seconds - (now - hits[0])) + 1
                self._hits[key] = hits
                raise RateLimitExceeded(retry_after)
            hits.append(now)
            self._hits[key] = hits

    async def reset(self) -> None:
        async with self._lock:
            self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def client_ip(request) -> str:
    # Only trust X-Forwarded-For when the deployment explicitly says a reverse
    # proxy overwrites it. Otherwise a client could spoof the header and dodge
    # every IP-based rate limit.
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
