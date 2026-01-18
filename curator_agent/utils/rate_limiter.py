"""Rate limiting utilities for API and web requests."""

import asyncio
import logging
import time
from collections import deque
from functools import wraps
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")

logger = logging.getLogger(__name__)


class RateLimiter:
    """Token bucket rate limiter for async operations.

    Limits the number of requests that can be made per minute.
    Thread-safe for use in async contexts.

    Example:
        limiter = RateLimiter(requests_per_minute=30)

        async def fetch_url(url):
            await limiter.acquire()
            return await client.get(url)

        # Or use execute() for cleaner code:
        result = await limiter.execute(client.get, url)
    """

    def __init__(self, requests_per_minute: int):
        """Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests allowed per minute
        """
        if requests_per_minute < 1:
            raise ValueError("requests_per_minute must be at least 1")

        self.rate = requests_per_minute
        self.interval = 60.0 / requests_per_minute
        self.timestamps: deque[float] = deque(maxlen=requests_per_minute)
        self._lock = asyncio.Lock()
        self._total_requests = 0
        self._total_wait_time = 0.0

    async def acquire(self) -> None:
        """Wait until a request slot is available.

        This method blocks until the rate limit allows another request.
        """
        async with self._lock:
            now = time.monotonic()

            # Remove timestamps older than 60 seconds
            while self.timestamps and now - self.timestamps[0] > 60:
                self.timestamps.popleft()

            # If at capacity, wait for oldest to expire
            if len(self.timestamps) >= self.rate:
                sleep_time = 60 - (now - self.timestamps[0])
                if sleep_time > 0:
                    logger.debug(
                        "Rate limit reached, waiting %.2f seconds", sleep_time
                    )
                    self._total_wait_time += sleep_time
                    await asyncio.sleep(sleep_time)
                    # Remove expired timestamps after sleep
                    now = time.monotonic()
                    while self.timestamps and now - self.timestamps[0] > 60:
                        self.timestamps.popleft()

            self.timestamps.append(time.monotonic())
            self._total_requests += 1

    async def execute(
        self, func: Callable[..., Awaitable[T]], *args, **kwargs
    ) -> T:
        """Execute an async function with rate limiting.

        Args:
            func: Async function to execute
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function

        Returns:
            Result of the function
        """
        await self.acquire()
        return await func(*args, **kwargs)

    @property
    def current_usage(self) -> int:
        """Get current number of requests in the window."""
        now = time.monotonic()
        # Count non-expired timestamps
        return sum(1 for ts in self.timestamps if now - ts <= 60)

    @property
    def stats(self) -> dict:
        """Get rate limiter statistics."""
        return {
            "rate_limit": self.rate,
            "total_requests": self._total_requests,
            "total_wait_time_seconds": round(self._total_wait_time, 2),
            "current_window_usage": self.current_usage,
        }

    def reset_stats(self) -> None:
        """Reset statistics counters."""
        self._total_requests = 0
        self._total_wait_time = 0.0


class SyncRateLimiter:
    """Synchronous rate limiter for non-async contexts.

    Example:
        limiter = SyncRateLimiter(requests_per_minute=30)

        def fetch_url(url):
            limiter.acquire()
            return requests.get(url)
    """

    def __init__(self, requests_per_minute: int):
        """Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests allowed per minute
        """
        if requests_per_minute < 1:
            raise ValueError("requests_per_minute must be at least 1")

        self.rate = requests_per_minute
        self.timestamps: deque[float] = deque(maxlen=requests_per_minute)
        self._total_requests = 0
        self._total_wait_time = 0.0

    def acquire(self) -> None:
        """Wait until a request slot is available."""
        now = time.monotonic()

        # Remove timestamps older than 60 seconds
        while self.timestamps and now - self.timestamps[0] > 60:
            self.timestamps.popleft()

        # If at capacity, wait for oldest to expire
        if len(self.timestamps) >= self.rate:
            sleep_time = 60 - (now - self.timestamps[0])
            if sleep_time > 0:
                logger.debug("Rate limit reached, waiting %.2f seconds", sleep_time)
                self._total_wait_time += sleep_time
                time.sleep(sleep_time)
                # Remove expired timestamps after sleep
                now = time.monotonic()
                while self.timestamps and now - self.timestamps[0] > 60:
                    self.timestamps.popleft()

        self.timestamps.append(time.monotonic())
        self._total_requests += 1

    def execute(self, func: Callable[..., T], *args, **kwargs) -> T:
        """Execute a function with rate limiting.

        Args:
            func: Function to execute
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function

        Returns:
            Result of the function
        """
        self.acquire()
        return func(*args, **kwargs)

    @property
    def stats(self) -> dict:
        """Get rate limiter statistics."""
        return {
            "rate_limit": self.rate,
            "total_requests": self._total_requests,
            "total_wait_time_seconds": round(self._total_wait_time, 2),
        }


def rate_limited(limiter: RateLimiter):
    """Decorator to rate limit an async function.

    Args:
        limiter: RateLimiter instance to use

    Example:
        limiter = RateLimiter(30)

        @rate_limited(limiter)
        async def fetch_url(url):
            return await client.get(url)
    """

    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            await limiter.acquire()
            return await func(*args, **kwargs)

        return wrapper

    return decorator
