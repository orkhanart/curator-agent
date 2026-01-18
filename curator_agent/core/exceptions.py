"""Custom exceptions for curator_agent.

This module provides a hierarchy of custom exception classes that enable:
- Specific error handling instead of broad except blocks
- Contextual error messages with recovery suggestions
- Proper error chaining with `from` clause
"""

from typing import Any, Optional


class CuratorAgentError(Exception):
    """Base exception for all curator_agent errors.

    All custom exceptions inherit from this class, allowing handlers
    to catch all application-specific errors with a single except block
    when appropriate.

    Attributes:
        message: Human-readable error description
        context: Optional dict with additional error context
        recovery_hint: Optional suggestion for how to recover
    """

    def __init__(
        self,
        message: str,
        context: Optional[dict[str, Any]] = None,
        recovery_hint: Optional[str] = None,
    ):
        self.message = message
        self.context = context or {}
        self.recovery_hint = recovery_hint
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        """Format the full error message."""
        parts = [self.message]

        if self.context:
            context_str = ", ".join(f"{k}={v!r}" for k, v in self.context.items())
            parts.append(f"[{context_str}]")

        if self.recovery_hint:
            parts.append(f"Hint: {self.recovery_hint}")

        return " ".join(parts)


class ConfigurationError(CuratorAgentError):
    """Raised when configuration is invalid or missing.

    Examples:
        - Missing API keys (Notion, Claude)
        - Invalid database path
        - Malformed configuration file
    """
    pass


class DatabaseError(CuratorAgentError):
    """Raised for database connection or query errors.

    Examples:
        - Connection failures
        - Query execution errors
        - Transaction failures
        - Schema migration issues
    """
    pass


class SyncError(CuratorAgentError):
    """Raised when Notion sync fails.

    Examples:
        - API rate limits
        - Network failures during sync
        - Data format mismatches
        - Permission errors
    """

    def __init__(
        self,
        message: str,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if entity_type:
            context["entity_type"] = entity_type
        if entity_id:
            context["entity_id"] = entity_id
        super().__init__(message, context=context, **kwargs)


class ResearchError(CuratorAgentError):
    """Raised when research operations fail.

    Examples:
        - Web scraping failures
        - Claude API errors
        - Query generation failures
    """

    def __init__(
        self,
        message: str,
        category: Optional[str] = None,
        query: Optional[str] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if category:
            context["category"] = category
        if query:
            context["query"] = query
        super().__init__(message, context=context, **kwargs)


class ValidationError(CuratorAgentError):
    """Raised when data validation fails.

    Examples:
        - Invalid opportunity data
        - Missing required fields
        - Data type mismatches
    """

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        value: Optional[Any] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if field:
            context["field"] = field
        if value is not None:
            context["value"] = value
        super().__init__(message, context=context, **kwargs)


class RateLimitError(ResearchError):
    """Raised when rate limits are exceeded.

    Provides retry_after hint when available.
    """

    def __init__(
        self,
        message: str,
        retry_after: Optional[int] = None,
        **kwargs,
    ):
        if retry_after:
            kwargs.setdefault("recovery_hint", f"Retry after {retry_after} seconds")
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class VerificationError(ResearchError):
    """Raised when URL verification fails.

    Examples:
        - URL not reachable
        - Invalid SSL certificate
        - Content not matching expected format
    """

    def __init__(
        self,
        message: str,
        url: Optional[str] = None,
        status_code: Optional[int] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if url:
            context["url"] = url
        if status_code:
            context["status_code"] = status_code
        super().__init__(message, context=context, **kwargs)


class ParseError(CuratorAgentError):
    """Raised when parsing fails (dates, URLs, HTML).

    Examples:
        - Invalid date format
        - Malformed URL
        - Unparseable HTML structure
    """

    def __init__(
        self,
        message: str,
        input_value: Optional[str] = None,
        expected_format: Optional[str] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if input_value:
            # Truncate long inputs
            context["input"] = input_value[:100] + "..." if len(input_value) > 100 else input_value
        if expected_format:
            context["expected_format"] = expected_format
        super().__init__(message, context=context, **kwargs)


class SchedulerError(CuratorAgentError):
    """Raised when scheduler operations fail.

    Examples:
        - Job registration failures
        - Invalid cron expressions
        - Job execution failures
    """

    def __init__(
        self,
        message: str,
        job_id: Optional[str] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if job_id:
            context["job_id"] = job_id
        super().__init__(message, context=context, **kwargs)


class ScrapingError(ResearchError):
    """Raised when web scraping fails.

    Examples:
        - Page not found
        - Timeout during fetch
        - Blocked by robot protection
    """

    def __init__(
        self,
        message: str,
        url: Optional[str] = None,
        status_code: Optional[int] = None,
        **kwargs,
    ):
        context = kwargs.pop("context", {})
        if url:
            context["url"] = url
        if status_code:
            context["status_code"] = status_code
        super().__init__(message, context=context, **kwargs)
