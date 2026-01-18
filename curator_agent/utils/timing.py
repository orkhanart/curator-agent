"""Performance timing utilities for measuring operation duration.

Provides decorators and context managers for timing function calls
and logging performance metrics.
"""

import asyncio
import functools
import time
from contextlib import contextmanager
from typing import Any, Awaitable, Callable, ParamSpec, TypeVar

from curator_agent.core.logging_config import get_logger

perf_logger = get_logger("performance")

P = ParamSpec("P")
T = TypeVar("T")


@contextmanager
def timed_operation(operation_name: str, **context: Any):
    """Context manager for timing operations.

    Args:
        operation_name: Name of the operation being timed
        **context: Additional context to include in the log

    Yields:
        None

    Example:
        >>> with timed_operation("fetch_opportunities", url="https://example.com"):
        ...     # do work
        ...     pass
    """
    start = time.perf_counter()
    try:
        yield
    finally:
        elapsed_ms = (time.perf_counter() - start) * 1000
        perf_logger.info(
            f"{operation_name} completed in {elapsed_ms:.2f}ms",
            extra={
                "extra_data": {
                    "operation": operation_name,
                    "elapsed_ms": round(elapsed_ms, 2),
                    **context,
                }
            },
        )


def timed(func: Callable[P, T]) -> Callable[P, T]:
    """Decorator for timing synchronous function calls.

    Args:
        func: Function to time

    Returns:
        Wrapped function that logs execution time

    Example:
        >>> @timed
        ... def process_data(items: list) -> int:
        ...     return len(items)
    """
    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        with timed_operation(func.__qualname__):
            return func(*args, **kwargs)
    return wrapper


def timed_async(func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Decorator for timing async function calls.

    Args:
        func: Async function to time

    Returns:
        Wrapped async function that logs execution time

    Example:
        >>> @timed_async
        ... async def fetch_data(url: str) -> dict:
        ...     return await client.get(url)
    """
    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        start = time.perf_counter()
        try:
            return await func(*args, **kwargs)
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            perf_logger.info(
                f"{func.__qualname__} completed in {elapsed_ms:.2f}ms",
                extra={
                    "extra_data": {
                        "operation": func.__qualname__,
                        "elapsed_ms": round(elapsed_ms, 2),
                    }
                },
            )
    return wrapper


class OperationTimer:
    """Timer class for manual timing control.

    Useful when you need to track multiple phases within an operation.

    Example:
        >>> timer = OperationTimer("data_import")
        >>> timer.start()
        >>> # phase 1
        >>> timer.checkpoint("parsed_file")
        >>> # phase 2
        >>> timer.checkpoint("validated_data")
        >>> # phase 3
        >>> timer.stop()
    """

    def __init__(self, operation_name: str) -> None:
        self.operation_name = operation_name
        self.start_time: float | None = None
        self.checkpoints: list[tuple[str, float]] = []

    def start(self) -> "OperationTimer":
        """Start the timer."""
        self.start_time = time.perf_counter()
        self.checkpoints = []
        return self

    def checkpoint(self, name: str) -> float:
        """Record a checkpoint and return elapsed time since start.

        Args:
            name: Name of this checkpoint

        Returns:
            Elapsed time in milliseconds since start
        """
        if self.start_time is None:
            raise RuntimeError("Timer not started. Call start() first.")

        elapsed = (time.perf_counter() - self.start_time) * 1000
        self.checkpoints.append((name, elapsed))

        perf_logger.debug(
            f"{self.operation_name} checkpoint '{name}' at {elapsed:.2f}ms",
            extra={
                "extra_data": {
                    "operation": self.operation_name,
                    "checkpoint": name,
                    "elapsed_ms": round(elapsed, 2),
                }
            },
        )
        return elapsed

    def stop(self) -> float:
        """Stop the timer and log the final result.

        Returns:
            Total elapsed time in milliseconds
        """
        if self.start_time is None:
            raise RuntimeError("Timer not started. Call start() first.")

        total_elapsed = (time.perf_counter() - self.start_time) * 1000

        perf_logger.info(
            f"{self.operation_name} completed in {total_elapsed:.2f}ms",
            extra={
                "extra_data": {
                    "operation": self.operation_name,
                    "elapsed_ms": round(total_elapsed, 2),
                    "checkpoints": {
                        name: round(ms, 2) for name, ms in self.checkpoints
                    },
                }
            },
        )
        return total_elapsed


def log_slow_operation(
    threshold_ms: float = 1000.0,
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """Decorator that only logs if operation exceeds threshold.

    Args:
        threshold_ms: Minimum duration in ms to trigger logging

    Returns:
        Decorator function

    Example:
        >>> @log_slow_operation(threshold_ms=500)
        ... def maybe_slow_operation():
        ...     pass
    """
    def decorator(func: Callable[P, T]) -> Callable[P, T]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000
                if elapsed_ms >= threshold_ms:
                    perf_logger.warning(
                        f"{func.__qualname__} exceeded threshold: {elapsed_ms:.2f}ms > {threshold_ms}ms",
                        extra={
                            "extra_data": {
                                "operation": func.__qualname__,
                                "elapsed_ms": round(elapsed_ms, 2),
                                "threshold_ms": threshold_ms,
                            }
                        },
                    )
        return wrapper
    return decorator
