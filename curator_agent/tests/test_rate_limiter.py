"""Tests for rate limiting utilities."""

import asyncio
import time

import pytest

from curator_agent.utils.rate_limiter import (
    RateLimiter,
    SyncRateLimiter,
    rate_limited,
)


class TestRateLimiterInit:
    """Tests for RateLimiter initialization."""

    def test_valid_rate(self):
        """Valid rate should initialize correctly."""
        limiter = RateLimiter(requests_per_minute=30)
        assert limiter.rate == 30
        assert limiter.interval == 2.0  # 60/30

    def test_min_rate(self):
        """Minimum rate of 1 should work."""
        limiter = RateLimiter(requests_per_minute=1)
        assert limiter.rate == 1
        assert limiter.interval == 60.0

    def test_zero_rate_rejected(self):
        """Zero rate should raise ValueError."""
        with pytest.raises(ValueError) as exc_info:
            RateLimiter(requests_per_minute=0)
        assert "at least 1" in str(exc_info.value)

    def test_negative_rate_rejected(self):
        """Negative rate should raise ValueError."""
        with pytest.raises(ValueError):
            RateLimiter(requests_per_minute=-5)


class TestRateLimiterAcquire:
    """Tests for async rate limiter acquire behavior."""

    @pytest.mark.asyncio
    async def test_acquire_under_limit(self):
        """Acquire should not block when under limit."""
        limiter = RateLimiter(requests_per_minute=60)

        start = time.monotonic()
        await limiter.acquire()
        elapsed = time.monotonic() - start

        assert elapsed < 0.1  # Should be nearly instant

    @pytest.mark.asyncio
    async def test_multiple_acquires_under_limit(self):
        """Multiple acquires under limit should not block."""
        limiter = RateLimiter(requests_per_minute=60)

        start = time.monotonic()
        for _ in range(5):
            await limiter.acquire()
        elapsed = time.monotonic() - start

        assert elapsed < 0.5  # All 5 should be fast

    @pytest.mark.asyncio
    async def test_acquire_at_limit_blocks(self):
        """Acquire at rate limit should block."""
        # Very low rate to trigger blocking quickly
        limiter = RateLimiter(requests_per_minute=2)

        # Fill up the quota
        await limiter.acquire()
        await limiter.acquire()

        # Next acquire should block
        start = time.monotonic()

        # Use a short timeout to avoid long test times
        try:
            await asyncio.wait_for(limiter.acquire(), timeout=0.5)
        except asyncio.TimeoutError:
            # Expected - it should block
            pass

        elapsed = time.monotonic() - start
        assert elapsed >= 0.4  # Should have waited


class TestRateLimiterExecute:
    """Tests for rate limiter execute method."""

    @pytest.mark.asyncio
    async def test_execute_calls_function(self):
        """Execute should call the provided function."""
        limiter = RateLimiter(requests_per_minute=60)
        called = False

        async def test_func():
            nonlocal called
            called = True
            return "result"

        result = await limiter.execute(test_func)

        assert called
        assert result == "result"

    @pytest.mark.asyncio
    async def test_execute_passes_args(self):
        """Execute should pass args and kwargs to function."""
        limiter = RateLimiter(requests_per_minute=60)

        async def add(a, b, multiplier=1):
            return (a + b) * multiplier

        result = await limiter.execute(add, 2, 3, multiplier=2)
        assert result == 10

    @pytest.mark.asyncio
    async def test_execute_propagates_exception(self):
        """Execute should propagate exceptions from the function."""
        limiter = RateLimiter(requests_per_minute=60)

        async def failing_func():
            raise ValueError("Test error")

        with pytest.raises(ValueError) as exc_info:
            await limiter.execute(failing_func)

        assert "Test error" in str(exc_info.value)


class TestRateLimiterStats:
    """Tests for rate limiter statistics."""

    @pytest.mark.asyncio
    async def test_stats_initial_state(self):
        """Stats should be zero initially."""
        limiter = RateLimiter(requests_per_minute=30)
        stats = limiter.stats

        assert stats["rate_limit"] == 30
        assert stats["total_requests"] == 0
        assert stats["total_wait_time_seconds"] == 0

    @pytest.mark.asyncio
    async def test_stats_after_requests(self):
        """Stats should track requests."""
        limiter = RateLimiter(requests_per_minute=60)

        for _ in range(5):
            await limiter.acquire()

        stats = limiter.stats
        assert stats["total_requests"] == 5

    @pytest.mark.asyncio
    async def test_current_usage(self):
        """Current usage should track active requests in window."""
        limiter = RateLimiter(requests_per_minute=60)

        await limiter.acquire()
        await limiter.acquire()
        await limiter.acquire()

        assert limiter.current_usage == 3

    @pytest.mark.asyncio
    async def test_reset_stats(self):
        """Reset should clear statistics."""
        limiter = RateLimiter(requests_per_minute=60)

        await limiter.acquire()
        await limiter.acquire()

        limiter.reset_stats()
        stats = limiter.stats

        assert stats["total_requests"] == 0
        assert stats["total_wait_time_seconds"] == 0


class TestSyncRateLimiterInit:
    """Tests for SyncRateLimiter initialization."""

    def test_valid_rate(self):
        """Valid rate should initialize correctly."""
        limiter = SyncRateLimiter(requests_per_minute=30)
        assert limiter.rate == 30

    def test_zero_rate_rejected(self):
        """Zero rate should raise ValueError."""
        with pytest.raises(ValueError):
            SyncRateLimiter(requests_per_minute=0)

    def test_negative_rate_rejected(self):
        """Negative rate should raise ValueError."""
        with pytest.raises(ValueError):
            SyncRateLimiter(requests_per_minute=-1)


class TestSyncRateLimiterAcquire:
    """Tests for sync rate limiter acquire behavior."""

    def test_acquire_under_limit(self):
        """Acquire should not block when under limit."""
        limiter = SyncRateLimiter(requests_per_minute=60)

        start = time.monotonic()
        limiter.acquire()
        elapsed = time.monotonic() - start

        assert elapsed < 0.1

    def test_multiple_acquires_under_limit(self):
        """Multiple acquires under limit should not block."""
        limiter = SyncRateLimiter(requests_per_minute=60)

        start = time.monotonic()
        for _ in range(5):
            limiter.acquire()
        elapsed = time.monotonic() - start

        assert elapsed < 0.5


class TestSyncRateLimiterExecute:
    """Tests for sync rate limiter execute method."""

    def test_execute_calls_function(self):
        """Execute should call the provided function."""
        limiter = SyncRateLimiter(requests_per_minute=60)

        def double(x):
            return x * 2

        result = limiter.execute(double, 5)
        assert result == 10

    def test_execute_passes_kwargs(self):
        """Execute should pass kwargs to function."""
        limiter = SyncRateLimiter(requests_per_minute=60)

        def greet(name, greeting="Hello"):
            return f"{greeting}, {name}!"

        result = limiter.execute(greet, "World", greeting="Hi")
        assert result == "Hi, World!"


class TestSyncRateLimiterStats:
    """Tests for sync rate limiter statistics."""

    def test_stats_tracking(self):
        """Stats should track requests."""
        limiter = SyncRateLimiter(requests_per_minute=60)

        for _ in range(3):
            limiter.acquire()

        stats = limiter.stats
        assert stats["rate_limit"] == 60
        assert stats["total_requests"] == 3


class TestRateLimitedDecorator:
    """Tests for the rate_limited decorator."""

    @pytest.mark.asyncio
    async def test_decorator_limits_calls(self):
        """Decorator should enforce rate limiting."""
        limiter = RateLimiter(requests_per_minute=60)
        call_count = 0

        @rate_limited(limiter)
        async def tracked_func():
            nonlocal call_count
            call_count += 1
            return call_count

        # Make several calls
        for _ in range(5):
            await tracked_func()

        assert call_count == 5
        assert limiter.stats["total_requests"] == 5

    @pytest.mark.asyncio
    async def test_decorator_preserves_return_value(self):
        """Decorator should preserve function return value."""
        limiter = RateLimiter(requests_per_minute=60)

        @rate_limited(limiter)
        async def get_value():
            return {"key": "value"}

        result = await get_value()
        assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_decorator_preserves_function_name(self):
        """Decorator should preserve function metadata."""
        limiter = RateLimiter(requests_per_minute=60)

        @rate_limited(limiter)
        async def my_function():
            """My docstring."""
            pass

        assert my_function.__name__ == "my_function"
        assert "My docstring" in my_function.__doc__

    @pytest.mark.asyncio
    async def test_decorator_propagates_exception(self):
        """Decorator should propagate exceptions."""
        limiter = RateLimiter(requests_per_minute=60)

        @rate_limited(limiter)
        async def failing():
            raise RuntimeError("Oops")

        with pytest.raises(RuntimeError) as exc_info:
            await failing()

        assert "Oops" in str(exc_info.value)


class TestRateLimiterConcurrency:
    """Tests for rate limiter behavior under concurrent access."""

    @pytest.mark.asyncio
    async def test_concurrent_acquires_respect_limit(self):
        """Concurrent acquires should respect the rate limit."""
        limiter = RateLimiter(requests_per_minute=10)
        acquired_count = 0

        async def acquire_and_count():
            nonlocal acquired_count
            await limiter.acquire()
            acquired_count += 1

        # Launch many concurrent tasks
        tasks = [acquire_and_count() for _ in range(5)]
        await asyncio.gather(*tasks)

        # All should complete (under limit)
        assert acquired_count == 5
        assert limiter.stats["total_requests"] == 5

    @pytest.mark.asyncio
    async def test_rapid_requests_tracked(self):
        """Rapid requests should all be tracked."""
        limiter = RateLimiter(requests_per_minute=100)

        # Fire off requests quickly
        for _ in range(10):
            await limiter.acquire()

        assert limiter.stats["total_requests"] == 10
        assert limiter.current_usage == 10
