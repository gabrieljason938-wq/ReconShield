import abc
import asyncio
import time
from typing import Dict, List, Optional, Tuple
from fastapi import Request
from backend.app.core.config import settings
from backend.app.core.exceptions import RateLimitedException


class RateLimiterBackend(abc.ABC):
    """
    Abstract rate limiting backend contract.
    Permits transparent substitution of InMemoryRateLimiter with RedisRateLimiter
    in clustered or multi-worker production deployments without altering route dependencies.
    """

    @abc.abstractmethod
    async def is_rate_limited(
        self, key: str, limit: int, window_seconds: int
    ) -> Tuple[bool, int, int]:
        """
        Evaluates whether an identified entity (IP or User) has exceeded its permitted quota.

        Args:
            key: Unique bucket identifier (e.g. 'ip:192.168.1.1:login' or 'user:u-001:create_assessment').
            limit: Maximum allowed requests within the window.
            window_seconds: Duration of the sliding window in seconds.

        Returns:
            Tuple of (is_limited: bool, remaining_quota: int, retry_after_seconds: int)
        """
        pass

    @abc.abstractmethod
    async def reset(self, key: Optional[str] = None) -> None:
        """Resets rate limiting state for a specific key, or flushes all buckets if key is None."""
        pass


class InMemoryRateLimiter(RateLimiterBackend):
    """
    Thread-safe and asyncio-safe in-memory sliding window rate limiter.
    Maintains timestamp lists per key and automatically purges expired entries.
    """

    def __init__(self):
        self._records: Dict[str, List[float]] = {}
        self._lock = asyncio.Lock()

    async def is_rate_limited(
        self, key: str, limit: int, window_seconds: int
    ) -> Tuple[bool, int, int]:
        async with self._lock:
            now = time.time()
            cutoff = now - float(window_seconds)

            # Retrieve and purge records outside the sliding window
            records = [t for t in self._records.get(key, []) if t > cutoff]

            if len(records) >= limit:
                # Quota exceeded: calculate retry-after based on oldest entry in window
                oldest_in_window = records[0]
                retry_after = max(1, int(oldest_in_window + window_seconds - now))
                self._records[key] = records
                return True, 0, retry_after

            # Within quota: append current timestamp
            records.append(now)
            self._records[key] = records
            remaining = max(0, limit - len(records))
            return False, remaining, 0

    async def reset(self, key: Optional[str] = None) -> None:
        async with self._lock:
            if key is None:
                self._records.clear()
            else:
                self._records.pop(key, None)


# Singleton backend instance behind the abstract interface
_rate_limiter_instance: RateLimiterBackend = InMemoryRateLimiter()


def get_rate_limiter() -> RateLimiterBackend:
    """Returns the active RateLimiterBackend implementation."""
    return _rate_limiter_instance


async def reset_rate_limits(key: Optional[str] = None) -> None:
    """Utility function to clear rate limit buckets during testing."""
    await _rate_limiter_instance.reset(key)


class RateLimit:
    """
    FastAPI dependency for endpoint-level rate limiting.
    Enforces per-user rate limits for authenticated requests, and per-IP rate limits
    for unauthenticated or public requests.
    """

    def __init__(
        self,
        limit_name: str,
        default_limit: int = 60,
        window_seconds: int = 60,
    ):
        self.limit_name = limit_name
        self.default_limit = default_limit
        self.window_seconds = window_seconds

    async def __call__(self, request: Request) -> None:
        # 1. Resolve configurable limit from settings or fallback to default
        setting_attr = f"RATE_LIMIT_{self.limit_name.upper()}_PER_MINUTE"
        limit = getattr(settings, setting_attr, self.default_limit)

        # 2. Extract Client IP address
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "127.0.0.1"

        # 3. Check for authenticated user on request state or Authorization header
        user_id: Optional[str] = None
        if hasattr(request.state, "user") and request.state.user:
            user_id = str(request.state.user.id)
        else:
            auth_header = request.headers.get("authorization")
            if auth_header and auth_header.startswith("Bearer "):
                try:
                    from backend.app.core.exceptions import UnauthorizedException
                    from backend.app.core.security import decode_access_token

                    token = auth_header[7:].strip()
                    payload = decode_access_token(token)
                    user_id = str(payload.get("sub"))
                except (UnauthorizedException, AttributeError, KeyError):
                    pass

        # 4. Check limits:
        # If user is authenticated, check user bucket AND client IP bucket
        limiter = get_rate_limiter()
        keys_to_evaluate: List[str] = []

        if user_id:
            keys_to_evaluate.append(f"user:{user_id}:{self.limit_name}")
        keys_to_evaluate.append(f"ip:{client_ip}:{self.limit_name}")

        for bucket_key in keys_to_evaluate:
            is_limited, remaining, retry_after = await limiter.is_rate_limited(
                key=bucket_key,
                limit=limit,
                window_seconds=self.window_seconds,
            )
            if is_limited:
                # Store retry-after on request state for correlation
                request.state.rate_limit_retry_after = retry_after
                raise RateLimitedException(
                    message=f"Rate limit exceeded for {self.limit_name}. Please wait {retry_after} seconds before retrying.",
                    retry_after=retry_after,
                )
