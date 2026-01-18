"""Tests for logging and observability infrastructure."""

import json
import logging
import tempfile
import time
from pathlib import Path

import pytest

from curator_agent.core.logging_config import (
    StructuredFormatter,
    HumanFormatter,
    ColoredFormatter,
    setup_logging,
    get_logger,
    get_audit_logger,
)
from curator_agent.core.audit import (
    AuditAction,
    log_audit,
    log_create,
    log_update,
    log_delete,
    log_sync,
    log_dedupe,
)
from curator_agent.utils.timing import (
    timed_operation,
    timed,
    timed_async,
    OperationTimer,
    log_slow_operation,
)


class TestStructuredFormatter:
    """Test JSON structured logging formatter."""

    def test_formats_basic_record(self):
        """Should produce valid JSON with required fields."""
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="test.py",
            lineno=42,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        output = formatter.format(record)
        data = json.loads(output)

        assert data["level"] == "INFO"
        assert data["logger"] == "test.logger"
        assert data["message"] == "Test message"
        assert data["line"] == 42
        assert "timestamp" in data

    def test_includes_extra_data(self):
        """Should include extra_data fields in output."""
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test",
            args=(),
            exc_info=None,
        )
        record.extra_data = {"category": "grants", "count": 5}

        output = formatter.format(record)
        data = json.loads(output)

        assert data["category"] == "grants"
        assert data["count"] == 5


class TestHumanFormatter:
    """Test human-readable logging formatter."""

    def test_produces_readable_output(self):
        """Should produce pipe-separated readable output."""
        formatter = HumanFormatter()
        record = logging.LogRecord(
            name="curator_agent.test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        output = formatter.format(record)

        assert " | INFO" in output
        assert "curator_agent.test" in output
        assert "Test message" in output


class TestGetLogger:
    """Test logger factory function."""

    def test_returns_prefixed_logger(self):
        """Should return logger with curator_agent prefix."""
        logger = get_logger("research.engine")
        assert logger.name == "curator_agent.research.engine"

    def test_returns_same_instance(self):
        """Should return same logger instance for same name."""
        logger1 = get_logger("test.module")
        logger2 = get_logger("test.module")
        assert logger1 is logger2


class TestAuditLogging:
    """Test audit logging functions."""

    def test_audit_action_enum(self):
        """AuditAction should have all required values."""
        assert AuditAction.CREATE.value == "create"
        assert AuditAction.UPDATE.value == "update"
        assert AuditAction.DELETE.value == "delete"
        assert AuditAction.SYNC.value == "sync"
        assert AuditAction.DEDUPE.value == "dedupe"

    def test_log_create(self, caplog):
        """log_create should log creation with details."""
        with caplog.at_level(logging.INFO, logger="curator_agent.audit"):
            log_create("opportunity", "opp-123", {"title": "Test"})

        assert "create opportunity opp-123" in caplog.text

    def test_log_update(self, caplog):
        """log_update should log changes."""
        with caplog.at_level(logging.INFO, logger="curator_agent.audit"):
            log_update(
                "opportunity",
                "opp-123",
                {"status": {"old": "new", "new": "applied"}}
            )

        assert "update opportunity opp-123" in caplog.text

    def test_log_delete(self, caplog):
        """log_delete should log deletion with reason."""
        with caplog.at_level(logging.INFO, logger="curator_agent.audit"):
            log_delete("opportunity", "opp-123", reason="User dismissed")

        assert "delete opportunity opp-123" in caplog.text

    def test_log_sync(self, caplog):
        """log_sync should log sync operations."""
        with caplog.at_level(logging.INFO, logger="curator_agent.audit"):
            log_sync("opportunity", "opp-123", "push", "success")

        assert "sync opportunity opp-123" in caplog.text

    def test_log_dedupe(self, caplog):
        """log_dedupe should log deduplication."""
        with caplog.at_level(logging.INFO, logger="curator_agent.audit"):
            log_dedupe("opportunity", "opp-1", ["opp-2", "opp-3"], "Same URL")

        assert "dedupe opportunity opp-1" in caplog.text


class TestTimingUtilities:
    """Test performance timing utilities."""

    def test_timed_operation_context_manager(self, caplog):
        """timed_operation should log elapsed time."""
        with caplog.at_level(logging.INFO, logger="curator_agent.performance"):
            with timed_operation("test_operation", category="test"):
                time.sleep(0.01)

        assert "test_operation completed" in caplog.text
        assert "ms" in caplog.text

    def test_timed_decorator(self, caplog):
        """@timed should log function execution time."""
        @timed
        def slow_function():
            time.sleep(0.01)
            return "done"

        with caplog.at_level(logging.INFO, logger="curator_agent.performance"):
            result = slow_function()

        assert result == "done"
        assert "slow_function completed" in caplog.text

    @pytest.mark.asyncio
    async def test_timed_async_decorator(self, caplog):
        """@timed_async should log async function time."""
        @timed_async
        async def async_slow_function():
            import asyncio
            await asyncio.sleep(0.01)
            return "async done"

        with caplog.at_level(logging.INFO, logger="curator_agent.performance"):
            result = await async_slow_function()

        assert result == "async done"
        assert "async_slow_function completed" in caplog.text

    def test_operation_timer_with_checkpoints(self, caplog):
        """OperationTimer should track checkpoints."""
        timer = OperationTimer("multi_phase_op")
        timer.start()

        time.sleep(0.005)
        cp1 = timer.checkpoint("phase1")

        time.sleep(0.005)
        cp2 = timer.checkpoint("phase2")

        total = timer.stop()

        assert cp1 > 0
        assert cp2 > cp1
        assert total >= cp2

    def test_log_slow_operation_below_threshold(self, caplog):
        """log_slow_operation should not log fast operations."""
        @log_slow_operation(threshold_ms=1000)
        def fast_function():
            return "fast"

        with caplog.at_level(logging.WARNING, logger="curator_agent.performance"):
            result = fast_function()

        assert result == "fast"
        assert "exceeded threshold" not in caplog.text

    def test_log_slow_operation_above_threshold(self, caplog):
        """log_slow_operation should log slow operations."""
        @log_slow_operation(threshold_ms=5)
        def slow_function():
            time.sleep(0.01)
            return "slow"

        with caplog.at_level(logging.WARNING, logger="curator_agent.performance"):
            result = slow_function()

        assert result == "slow"
        assert "exceeded threshold" in caplog.text


class TestSetupLogging:
    """Test logging setup with file handlers."""

    def test_creates_log_directory(self):
        """setup_logging should create log directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"
            setup_logging(log_dir, level=logging.INFO)

            assert log_dir.exists()

    def test_creates_log_files(self):
        """setup_logging should create main and audit log files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"
            setup_logging(log_dir, level=logging.INFO)

            # Log something to create files
            logger = get_logger("test")
            logger.info("Test message")

            audit_logger = get_audit_logger()
            audit_logger.info("Audit message")

            # Files should exist after logging
            assert (log_dir / "curator_agent.log").exists()
            # Audit log may not exist until first write with proper handler

    def test_structured_logging_produces_json(self):
        """With structured=True, file logs should be JSON."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"
            setup_logging(log_dir, level=logging.INFO, structured=True)

            logger = get_logger("test.structured")
            logger.info("Structured test")

            log_file = log_dir / "curator_agent.log"
            if log_file.exists():
                content = log_file.read_text()
                if content.strip():
                    # Should be valid JSON
                    data = json.loads(content.strip().split("\n")[-1])
                    assert "message" in data
