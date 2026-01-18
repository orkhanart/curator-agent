"""Migration runner for programmatic migration execution."""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config

from curator_agent.config import get_config


logger = logging.getLogger(__name__)


def get_alembic_config() -> Config:
    """Get Alembic configuration."""
    # Find the alembic.ini file
    base_dir = Path(__file__).parent.parent
    alembic_ini = base_dir / "alembic.ini"

    if not alembic_ini.exists():
        raise FileNotFoundError(f"alembic.ini not found at {alembic_ini}")

    config = Config(str(alembic_ini))

    # Override the database URL with the actual path
    app_config = get_config()
    config.set_main_option("sqlalchemy.url", f"sqlite:///{app_config.db_path}")

    return config


def run_migrations() -> None:
    """Run all pending migrations.

    This should be called on application startup to ensure the database
    schema is up to date.
    """
    try:
        config = get_alembic_config()
        logger.info("Running database migrations...")
        command.upgrade(config, "head")
        logger.info("Database migrations completed")
    except Exception as e:
        logger.error("Failed to run migrations: %s", e)
        raise


def get_current_revision() -> str | None:
    """Get the current database revision."""
    from alembic.runtime.migration import MigrationContext
    from curator_agent.core.database import get_engine

    engine = get_engine()
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        return context.get_current_revision()


def get_pending_migrations() -> list[str]:
    """Get list of pending migrations."""
    from alembic.script import ScriptDirectory

    config = get_alembic_config()
    script = ScriptDirectory.from_config(config)

    current = get_current_revision()

    # Get all revisions from current to head
    pending = []
    for revision in script.iterate_revisions("head", current):
        if revision.revision != current:
            pending.append(revision.revision)

    return list(reversed(pending))


def create_migration(message: str, autogenerate: bool = True) -> str:
    """Create a new migration.

    Args:
        message: Description of the migration
        autogenerate: Whether to auto-detect model changes

    Returns:
        The revision ID of the new migration
    """
    config = get_alembic_config()

    if autogenerate:
        return command.revision(config, message=message, autogenerate=True)
    else:
        return command.revision(config, message=message)


def downgrade_migration(revision: str = "-1") -> None:
    """Downgrade to a specific revision.

    Args:
        revision: Target revision (default: one step back)
    """
    config = get_alembic_config()
    command.downgrade(config, revision)
