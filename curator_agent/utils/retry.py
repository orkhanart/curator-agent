"""Retry utilities for resilient API and HTTP operations.

Provides reusable retry decorators using tenacity for:
- Claude API calls (handles rate limits, timeouts, server errors)
- Notion API calls (handles rate limits, API errors)
- HTTP scraping (handles timeouts, connection errors, 5xx)

Usage:
    from curator_agent.utils.retry import with_claude_retry, with_http_retry

    @with_claude_retry
    def call_claude_api():
        ...

    # Or wrap inline:
    result = with_claude_retry(lambda: client.messages.create(...))()
"""

import logging
from functools import wraps
from typing import Any, Callable, TypeVar

import httpx
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    wait_fixed,
)

from curator_agent.core.logging_config import get_logger

logger = get_logger("utils.retry")

T = TypeVar("T")


# -----------------------------------------------------------------------------
# Logging callbacks for retry events
# -----------------------------------------------------------------------------


def _log_retry_attempt(retry_state: RetryCallState) -> None:
    """Log retry attempts with context."""
    exception = retry_state.outcome.exception() if retry_state.outcome else None
    func_name = getattr(retry_state.fn, "__name__", "unknown")

    logger.warning(
        "Retry attempt %d/%d for %s",
        retry_state.attempt_number,
        retry_state.retry_object.stop.max_attempt_number,
        func_name,
        extra={
            "extra_data": {
                "function": func_name,
                "attempt": retry_state.attempt_number,
                "error_type": type(exception).__name__ if exception else None,
                "error": str(exception) if exception else None,
            }
        },
    )


def _log_retry_exhausted(retry_state: RetryCallState) -> None:
    """Log when all retries are exhausted."""
    exception = retry_state.outcome.exception() if retry_state.outcome else None
    func_name = getattr(retry_state.fn, "__name__", "unknown")

    logger.error(
        "All retry attempts exhausted for %s after %d attempts",
        func_name,
        retry_state.attempt_number,
        extra={
            "extra_data": {
                "function": func_name,
                "total_attempts": retry_state.attempt_number,
                "final_error_type": type(exception).__name__ if exception else None,
                "final_error": str(exception) if exception else None,
            }
        },
    )


# -----------------------------------------------------------------------------
# Exception types for retry conditions
# -----------------------------------------------------------------------------

# Claude/Anthropic API exceptions - import dynamically to avoid hard dependency
def _get_anthropic_exceptions() -> tuple:
    """Get Anthropic exception types for retry conditions."""
    try:
        from anthropic import (
            APIConnectionError,
            APITimeoutError,
            InternalServerError,
            RateLimitError,
        )
        return (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)
    except ImportError:
        # If anthropic not installed, return empty tuple
        return ()


# HTTP exceptions that are retryable
HTTP_RETRYABLE_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx.ConnectError,
    httpx.RemoteProtocolError,
)


# -----------------------------------------------------------------------------
# Claude API Retry Configuration
# -----------------------------------------------------------------------------

# Retry decorator for Claude API calls
# - 3 attempts total
# - Exponential backoff: 1s, 2s, 4s
# - Retries on: timeout, connection error, rate limit, server error
CLAUDE_RETRY_CONFIG = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    before_sleep=_log_retry_attempt,
    reraise=True,
)


def with_claude_retry(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator to add retry logic for Claude API calls.

    Retries on:
    - APITimeoutError
    - APIConnectionError
    - RateLimitError (429)
    - InternalServerError (5xx)

    Does NOT retry on:
    - AuthenticationError (401) - bad API key
    - BadRequestError (400) - malformed request
    - NotFoundError (404) - wrong endpoint

    Example:
        @with_claude_retry
        def discover_opportunities(query: str):
            return client.messages.create(...)
    """
    anthropic_exceptions = _get_anthropic_exceptions()

    if not anthropic_exceptions:
        # No anthropic installed, return function unchanged
        return func

    @retry(
        retry=retry_if_exception_type(anthropic_exceptions),
        **CLAUDE_RETRY_CONFIG,
    )
    @wraps(func)
    def wrapper(*args, **kwargs) -> T:
        return func(*args, **kwargs)

    return wrapper


# -----------------------------------------------------------------------------
# HTTP Scraping Retry Configuration
# -----------------------------------------------------------------------------

# Retry decorator for HTTP scraping
# - 2 attempts total (scraping is less critical)
# - Fixed 2s wait between retries
# - Retries on: timeout, connection error, protocol error
HTTP_RETRY_CONFIG = dict(
    stop=stop_after_attempt(2),
    wait=wait_fixed(2),
    before_sleep=_log_retry_attempt,
    reraise=True,
)


def with_http_retry(func: Callable[..., T]) -> Callable[..., T]:
    """Decorator to add retry logic for HTTP scraping.

    Retries on:
    - TimeoutException
    - ConnectError
    - RemoteProtocolError

    Does NOT retry on:
    - HTTPStatusError (4xx/5xx) - let caller handle status codes

    Example:
        @with_http_retry
        async def fetch_page(url: str):
            async with httpx.AsyncClient() as client:
                return await client.get(url)
    """
    @retry(
        retry=retry_if_exception_type(HTTP_RETRYABLE_EXCEPTIONS),
        **HTTP_RETRY_CONFIG,
    )
    @wraps(func)
    def wrapper(*args, **kwargs) -> T:
        return func(*args, **kwargs)

    return wrapper


def with_http_retry_async(func: Callable[..., T]) -> Callable[..., T]:
    """Async version of HTTP retry decorator.

    Example:
        @with_http_retry_async
        async def fetch_page(url: str):
            ...
    """
    @retry(
        retry=retry_if_exception_type(HTTP_RETRYABLE_EXCEPTIONS),
        **HTTP_RETRY_CONFIG,
    )
    @wraps(func)
    async def wrapper(*args, **kwargs) -> T:
        return await func(*args, **kwargs)

    return wrapper


# -----------------------------------------------------------------------------
# Notion API Retry Configuration (for reference - already in notion_client.py)
# -----------------------------------------------------------------------------

# Note: Notion retry is already implemented in sync/notion_client.py
# This config is provided for consistency if we want to refactor later
NOTION_RETRY_CONFIG = dict(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    before_sleep=_log_retry_attempt,
    reraise=True,
)


# -----------------------------------------------------------------------------
# Generic retry wrapper for one-off use
# -----------------------------------------------------------------------------

def retry_on_exception(
    max_attempts: int = 3,
    exceptions: tuple = (Exception,),
    backoff_multiplier: float = 1.0,
    max_backoff: float = 10.0,
) -> Callable:
    """Create a custom retry decorator.

    Args:
        max_attempts: Maximum number of retry attempts
        exceptions: Tuple of exception types to retry on
        backoff_multiplier: Multiplier for exponential backoff
        max_backoff: Maximum wait time between retries

    Example:
        @retry_on_exception(max_attempts=5, exceptions=(ValueError, IOError))
        def flaky_operation():
            ...
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @retry(
            retry=retry_if_exception_type(exceptions),
            stop=stop_after_attempt(max_attempts),
            wait=wait_exponential(multiplier=backoff_multiplier, max=max_backoff),
            before_sleep=_log_retry_attempt,
            reraise=True,
        )
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            return func(*args, **kwargs)

        return wrapper

    return decorator
