"""Configuration management for Curator Agent."""

import os
from pathlib import Path
from typing import Optional

import keyring
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Application paths
APP_NAME = "CuratorAgent"
APP_DIR = Path.home() / ".curator-agent"
DATA_DIR = APP_DIR / "data"
DB_PATH = DATA_DIR / "curator.db"
LOG_DIR = APP_DIR / "logs"

# Ensure directories exist
APP_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Keyring service name
KEYRING_SERVICE = "curator-agent"


class NotionConfig(BaseSettings):
    """Notion API configuration."""

    model_config = SettingsConfigDict(
        env_prefix="NOTION_",
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_key: Optional[str] = None

    # Database IDs from CLAUDE.md
    opportunities_db: str = "2e155322-1815-8055-8dcf-000ba7126ae1"
    sources_db: str = "e28f6be1-ca55-4703-8f16-186af68572c0"
    directories_db: str = "cb9221a5-be10-4170-9078-be2d9d56cea0"
    curators_db: str = "7446e51e-ab0c-4a88-b303-bd91edbe5530"
    institutions_db: str = "793e733f-0519-4aaf-b327-28488fcc2ded"


class ClaudeConfig(BaseSettings):
    """Claude API configuration."""

    model_config = SettingsConfigDict(
        env_prefix="ANTHROPIC_",
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_key: Optional[str] = None
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096


class SchedulerConfig(BaseSettings):
    """Background job scheduler configuration."""

    model_config = SettingsConfigDict(
        env_prefix="SCHEDULER_",
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    deadline_alerts_interval_hours: int = 1
    notion_sync_interval_hours: int = 6
    url_verification_hour: int = 3  # 3 AM
    source_scan_hour: int = 6  # 6 AM
    weekly_research_day: str = "sun"  # Sunday
    weekly_research_hour: int = 2  # 2 AM


class ResearchConfig(BaseSettings):
    """Research engine configuration."""

    model_config = SettingsConfigDict(
        env_prefix="RESEARCH_",
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Relevance scoring thresholds
    high_relevance_min: float = 0.7
    medium_relevance_min: float = 0.4

    # Request settings
    request_timeout: int = 30
    max_concurrent_requests: int = 5
    user_agent: str = "CuratorAgent/1.0 (Art Opportunity Research)"

    # Rate limiting
    requests_per_minute: int = 30

    @field_validator("max_concurrent_requests")
    @classmethod
    def validate_concurrent_requests(cls, v: int) -> int:
        """Validate concurrent requests is within safe bounds."""
        if not 1 <= v <= 20:
            raise ValueError("max_concurrent_requests must be between 1 and 20")
        return v

    @field_validator("requests_per_minute")
    @classmethod
    def validate_requests_per_minute(cls, v: int) -> int:
        """Validate rate limit is within reasonable bounds."""
        if not 1 <= v <= 120:
            raise ValueError("requests_per_minute must be between 1 and 120")
        return v

    @field_validator("request_timeout")
    @classmethod
    def validate_request_timeout(cls, v: int) -> int:
        """Validate timeout is within reasonable bounds."""
        if not 5 <= v <= 120:
            raise ValueError("request_timeout must be between 5 and 120 seconds")
        return v

    @field_validator("high_relevance_min", "medium_relevance_min")
    @classmethod
    def validate_relevance_thresholds(cls, v: float) -> float:
        """Validate relevance thresholds are between 0 and 1."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("Relevance thresholds must be between 0.0 and 1.0")
        return v


class UIConfig(BaseSettings):
    """UI configuration."""

    model_config = SettingsConfigDict(
        env_prefix="UI_",
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    window_width: int = 1200
    window_height: int = 800
    show_system_tray: bool = True
    start_minimized: bool = False
    theme: str = "system"  # system, light, dark


class LoggingConfig(BaseSettings):
    """Logging configuration."""

    model_config = SettingsConfigDict(
        env_prefix="LOG_",
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    level: str = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    structured: bool = False  # Use JSON format for file logs
    colored: bool = True  # Use colored console output
    max_bytes: int = 10 * 1024 * 1024  # 10MB per log file
    backup_count: int = 5  # Number of backup files to keep

    # Module-specific log levels (optional overrides)
    research_level: Optional[str] = None
    sync_level: Optional[str] = None
    scheduler_level: Optional[str] = None
    ui_level: Optional[str] = None

    def get_level_int(self) -> int:
        """Convert level string to logging constant."""
        import logging
        return getattr(logging, self.level.upper(), logging.INFO)

    def get_module_levels(self) -> dict[str, int]:
        """Get module-specific log levels as a dict."""
        import logging
        levels = {}
        for module, attr in [
            ("research", self.research_level),
            ("sync", self.sync_level),
            ("scheduler", self.scheduler_level),
            ("ui", self.ui_level),
        ]:
            if attr:
                levels[module] = getattr(logging, attr.upper(), logging.INFO)
        return levels


class AppConfig(BaseSettings):
    """Main application configuration."""

    model_config = SettingsConfigDict(
        env_file=APP_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Sub-configs
    notion: NotionConfig = Field(default_factory=NotionConfig)
    claude: ClaudeConfig = Field(default_factory=ClaudeConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    research: ResearchConfig = Field(default_factory=ResearchConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    # Paths (derived from constants)
    app_dir: Path = APP_DIR
    data_dir: Path = DATA_DIR
    db_path: Path = DB_PATH
    log_dir: Path = LOG_DIR

    # Legacy data paths (for migration)
    legacy_data_dir: Optional[Path] = None

    @model_validator(mode="after")
    def validate_paths(self) -> "AppConfig":
        """Validate that required paths are accessible."""
        import logging

        logger = logging.getLogger(__name__)

        for path_attr in ["data_dir", "log_dir"]:
            path = getattr(self, path_attr)
            if path.exists() and not os.access(path, os.W_OK):
                logger.warning(
                    "%s exists but is not writable: %s. Some features may not work.",
                    path_attr,
                    path,
                )

        return self

    def get_api_key(self, service: str) -> Optional[str]:
        """Get API key from keyring or config."""
        # Try keyring first
        key = keyring.get_password(KEYRING_SERVICE, service)
        if key:
            return key

        # Fall back to config
        if service == "notion":
            return self.notion.api_key
        elif service == "claude":
            return self.claude.api_key

        return None

    def set_api_key(self, service: str, key: str) -> None:
        """Store API key in keyring."""
        keyring.set_password(KEYRING_SERVICE, service, key)

    def delete_api_key(self, service: str) -> None:
        """Delete API key from keyring."""
        try:
            keyring.delete_password(KEYRING_SERVICE, service)
        except keyring.errors.PasswordDeleteError:
            pass


# Global config instance
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """Get or create the global config instance."""
    global _config
    if _config is None:
        _config = AppConfig()
    return _config


def reload_config() -> AppConfig:
    """Force reload the configuration."""
    global _config
    _config = AppConfig()
    return _config
