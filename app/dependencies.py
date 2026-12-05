"""FastAPI dependencies for API key authentication and write rate limiting."""

from collections import deque
import math
import os
import secrets
import threading
import time

from fastapi import Header, HTTPException, Request, status

DEFAULT_API_KEY = "dev-secret-key"


def get_configured_api_key() -> str:
    """Return the configured API key from the environment or a local default."""
    return os.getenv("TASKS_API_KEY", DEFAULT_API_KEY)


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
) -> str:
    """Validate the `x-api-key` header on protected write endpoints."""
    expected_key = get_configured_api_key()
    if not x_api_key or not secrets.compare_digest(x_api_key, expected_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return x_api_key


class RateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int = 30, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear all recorded request timestamps."""
        with self._lock:
            self._hits.clear()

    def __call__(self, request: Request) -> None:
        client_id = request.client.host if request.client else "unknown"
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            timestamps = self._hits.setdefault(client_id, deque())
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= self.max_requests:
                retry_after = max(1, math.ceil(timestamps[0] + self.window_seconds - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

            timestamps.append(now)


write_rate_limiter = RateLimiter(
    max_requests=int(os.getenv("TASKS_RATE_LIMIT_MAX", "30")),
    window_seconds=float(os.getenv("TASKS_RATE_LIMIT_WINDOW", "60")),
)
