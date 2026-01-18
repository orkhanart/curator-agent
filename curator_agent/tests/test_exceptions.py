"""Tests for custom exception hierarchy."""

import pytest

from curator_agent.core.exceptions import (
    CuratorAgentError,
    ConfigurationError,
    DatabaseError,
    ParseError,
    RateLimitError,
    ResearchError,
    ScrapingError,
    SchedulerError,
    SyncError,
    ValidationError,
    VerificationError,
)


class TestExceptionHierarchy:
    """Test exception class inheritance."""

    def test_all_exceptions_inherit_from_base(self):
        """All custom exceptions should inherit from CuratorAgentError."""
        exceptions = [
            ConfigurationError("test"),
            DatabaseError("test"),
            SyncError("test"),
            ResearchError("test"),
            ValidationError("test"),
            RateLimitError("test"),
            VerificationError("test"),
            ParseError("test"),
            SchedulerError("test"),
            ScrapingError("test"),
        ]

        for exc in exceptions:
            assert isinstance(exc, CuratorAgentError)
            assert isinstance(exc, Exception)

    def test_research_error_subtypes(self):
        """Research-related errors should inherit from ResearchError."""
        assert issubclass(RateLimitError, ResearchError)
        assert issubclass(VerificationError, ResearchError)
        assert issubclass(ScrapingError, ResearchError)

    def test_can_catch_all_with_base(self):
        """Should be able to catch all custom errors with base class."""
        with pytest.raises(CuratorAgentError):
            raise DatabaseError("test db error")

        with pytest.raises(CuratorAgentError):
            raise SyncError("test sync error")


class TestExceptionMessages:
    """Test exception message formatting."""

    def test_basic_message(self):
        """Basic message should be formatted correctly."""
        exc = CuratorAgentError("Something went wrong")
        assert str(exc) == "Something went wrong"

    def test_message_with_context(self):
        """Message with context should include context info."""
        exc = CuratorAgentError(
            "Operation failed",
            context={"file": "test.txt", "line": 42}
        )
        message = str(exc)
        assert "Operation failed" in message
        assert "file='test.txt'" in message
        assert "line=42" in message

    def test_message_with_recovery_hint(self):
        """Message with recovery hint should include hint."""
        exc = CuratorAgentError(
            "Connection failed",
            recovery_hint="Check your network connection"
        )
        message = str(exc)
        assert "Connection failed" in message
        assert "Hint: Check your network connection" in message

    def test_full_message_format(self):
        """Full message with all parts should be formatted correctly."""
        exc = CuratorAgentError(
            "Database error",
            context={"table": "opportunities"},
            recovery_hint="Retry the operation"
        )
        message = str(exc)
        assert "Database error" in message
        assert "table='opportunities'" in message
        assert "Hint: Retry the operation" in message


class TestSpecificExceptions:
    """Test specific exception classes."""

    def test_database_error(self):
        """DatabaseError should format correctly."""
        exc = DatabaseError(
            "Connection failed",
            context={"db_path": "/tmp/test.db"},
            recovery_hint="Check database file exists"
        )
        assert exc.message == "Connection failed"
        assert exc.context == {"db_path": "/tmp/test.db"}
        assert exc.recovery_hint == "Check database file exists"

    def test_sync_error_with_entity(self):
        """SyncError should include entity information."""
        exc = SyncError(
            "Failed to sync",
            entity_type="opportunity",
            entity_id="abc123"
        )
        assert exc.context["entity_type"] == "opportunity"
        assert exc.context["entity_id"] == "abc123"

    def test_research_error_with_category(self):
        """ResearchError should include category information."""
        exc = ResearchError(
            "Query failed",
            category="residencies",
            query="AI art residency"
        )
        assert exc.context["category"] == "residencies"
        assert exc.context["query"] == "AI art residency"

    def test_validation_error_with_field(self):
        """ValidationError should include field information."""
        exc = ValidationError(
            "Invalid value",
            field="deadline",
            value="not-a-date"
        )
        assert exc.context["field"] == "deadline"
        assert exc.context["value"] == "not-a-date"

    def test_rate_limit_error_with_retry(self):
        """RateLimitError should include retry_after."""
        exc = RateLimitError(
            "Too many requests",
            retry_after=30
        )
        assert exc.retry_after == 30
        assert "Retry after 30 seconds" in exc.recovery_hint

    def test_verification_error_with_url(self):
        """VerificationError should include URL information."""
        exc = VerificationError(
            "URL not found",
            url="https://example.com/404",
            status_code=404
        )
        assert exc.context["url"] == "https://example.com/404"
        assert exc.context["status_code"] == 404

    def test_parse_error_truncates_long_input(self):
        """ParseError should truncate long input values."""
        long_input = "x" * 200
        exc = ParseError("Failed to parse", input_value=long_input)
        assert len(exc.context["input"]) == 103  # 100 + "..."
        assert exc.context["input"].endswith("...")

    def test_scheduler_error_with_job_id(self):
        """SchedulerError should include job ID."""
        exc = SchedulerError("Job failed", job_id="weekly_research")
        assert exc.context["job_id"] == "weekly_research"

    def test_scraping_error_with_status(self):
        """ScrapingError should include URL and status code."""
        exc = ScrapingError(
            "Page blocked",
            url="https://example.com",
            status_code=403
        )
        assert exc.context["url"] == "https://example.com"
        assert exc.context["status_code"] == 403


class TestExceptionChaining:
    """Test exception chaining with 'from' clause."""

    def test_exception_chaining(self):
        """Exceptions should support proper chaining."""
        try:
            try:
                raise ValueError("Original error")
            except ValueError as e:
                raise DatabaseError("Wrapped error") from e
        except DatabaseError as exc:
            assert exc.__cause__ is not None
            assert isinstance(exc.__cause__, ValueError)
            assert str(exc.__cause__) == "Original error"

    def test_chained_exception_traceback(self):
        """Chained exceptions should preserve traceback."""
        original = ValueError("Root cause")
        wrapped = DatabaseError("Database failed")
        wrapped.__cause__ = original

        assert wrapped.__cause__ is original
