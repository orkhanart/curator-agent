"""Centralized logging configuration for Curator Agent.

This module provides:
- Structured JSON logging for file output
- Human-readable logging for console output
- Log rotation for file-based logs
- Separate audit log for tracking data changes
- Module-specific log level configuration
"""

import json
import logging
import logging.handlers
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class StructuredFormatter(logging.Formatter):
    """JSON formatter for structured logging.

    Produces machine-parseable log entries with consistent schema.
    """

    def format(self, record: logging.LogRecord) -> str:
        log_data: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add extra fields if provided via extra={"extra_data": {...}}
        if hasattr(record, "extra_data") and isinstance(record.extra_data, dict):
            log_data.update(record.extra_data)

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, default=str)


class HumanFormatter(logging.Formatter):
    """Human-readable formatter for console output.

    Uses a clean format with aligned columns for readability.
    """

    FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    def __init__(self) -> None:
        super().__init__(self.FORMAT, datefmt=self.DATE_FORMAT)


class ColoredFormatter(HumanFormatter):
    """Human-readable formatter with ANSI color codes for terminals."""

    COLORS = {
        "DEBUG": "\033[36m",      # Cyan
        "INFO": "\033[32m",       # Green
        "WARNING": "\033[33m",    # Yellow
        "ERROR": "\033[31m",      # Red
        "CRITICAL": "\033[1;31m", # Bold Red
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        # Add color to level name
        color = self.COLORS.get(record.levelname, "")
        record.levelname = f"{color}{record.levelname}{self.RESET}"
        return super().format(record)


def setup_logging(
    log_dir: Path,
    level: int = logging.INFO,
    structured: bool = False,
    colored: bool = True,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
    module_levels: dict[str, int] | None = None,
) -> None:
    """Configure application logging with rotation and formatting.

    Args:
        log_dir: Directory for log files
        level: Default logging level
        structured: Use JSON format for file logs
        colored: Use colored output for console (if terminal supports it)
        max_bytes: Max size per log file before rotation
        backup_count: Number of backup files to keep
        module_levels: Dict of module names to log levels for fine-grained control
    """
    log_dir.mkdir(parents=True, exist_ok=True)

    # Get or create root logger for curator_agent
    root_logger = logging.getLogger("curator_agent")
    root_logger.setLevel(logging.DEBUG)  # Capture all, let handlers filter

    # Clear existing handlers to avoid duplicates on reload
    root_logger.handlers.clear()

    # Console handler (always human-readable, optionally colored)
    console_handler = logging.StreamHandler()
    if colored:
        console_handler.setFormatter(ColoredFormatter())
    else:
        console_handler.setFormatter(HumanFormatter())
    console_handler.setLevel(level)
    root_logger.addHandler(console_handler)

    # Main file handler with rotation
    main_log_file = log_dir / "curator_agent.log"
    file_handler = logging.handlers.RotatingFileHandler(
        main_log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(
        StructuredFormatter() if structured else HumanFormatter()
    )
    file_handler.setLevel(level)
    root_logger.addHandler(file_handler)

    # Separate audit log (always structured JSON)
    audit_log_file = log_dir / "audit.log"
    audit_handler = logging.handlers.RotatingFileHandler(
        audit_log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    audit_handler.setFormatter(StructuredFormatter())
    audit_handler.setLevel(logging.INFO)

    audit_logger = logging.getLogger("curator_agent.audit")
    audit_logger.addHandler(audit_handler)
    audit_logger.propagate = False  # Don't duplicate to main log

    # Apply module-specific log levels
    if module_levels:
        for module_name, module_level in module_levels.items():
            module_logger = logging.getLogger(f"curator_agent.{module_name}")
            module_logger.setLevel(module_level)

    # Suppress noisy third-party loggers
    _configure_third_party_loggers()


def _configure_third_party_loggers() -> None:
    """Reduce noise from third-party libraries."""
    noisy_loggers = [
        "httpx",
        "httpcore",
        "apscheduler",
        "urllib3",
        "sqlalchemy.engine",
    ]
    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the curator_agent prefix.

    Args:
        name: Module name (e.g., "research.engine", "sync.notion")

    Returns:
        Logger instance with curator_agent.{name} prefix

    Example:
        >>> logger = get_logger("research.engine")
        >>> logger.info("Starting research", extra={"extra_data": {"category": "grants"}})
    """
    return logging.getLogger(f"curator_agent.{name}")


def get_audit_logger() -> logging.Logger:
    """Get the audit logger for tracking data changes.

    Returns:
        Logger instance for audit events
    """
    return logging.getLogger("curator_agent.audit")
