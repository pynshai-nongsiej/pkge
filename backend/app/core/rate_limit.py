from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

WINDOW_SECONDS = 60
_CLEANUP_INTERVAL = 300


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Small in-process sliding-window limiter.

    For multi-process production deployments, point REDIS_URL at Redis and use
    the same limits at the edge; this middleware protects single-node installs.
    """

    def __init__(self, app) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._last_cleanup = time.time()

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        if not settings.rate_limit_enabled:
            return await call_next(request)
        path = request.url.path
        if not path.startswith("/api") or path in {"/api/health", "/api/info"}:
            return await call_next(request)
        if path.startswith(("/api/docs", "/api/openapi.json", "/api/redoc")):
            return await call_next(request)

        is_auth = path in {"/api/auth/login", "/api/auth/register"}
        limit = settings.auth_rate_limit_per_minute if is_auth else settings.rate_limit_per_minute
        client = request.client.host if request.client else "unknown"
        key = f"{client}:{'auth' if is_auth else 'api'}"
        now = time.time()
        bucket = self._buckets[key]
        while bucket and now - bucket[0] > WINDOW_SECONDS:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(WINDOW_SECONDS - (now - bucket[0])))
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Slow down and try again shortly."},
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)

        if now - self._last_cleanup > _CLEANUP_INTERVAL:
            self._last_cleanup = now
            for bucket_key in list(self._buckets):
                if not self._buckets[bucket_key]:
                    del self._buckets[bucket_key]

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - len(bucket)))
        return response
