"""Database engine and session management."""

import logging
import threading
from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from curator_agent.config import get_config
from curator_agent.core.exceptions import DatabaseError


logger = logging.getLogger(__name__)


# Enable WAL mode for better concurrent access
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=30000")  # 30 second timeout
    cursor.execute("PRAGMA synchronous=NORMAL")  # Faster writes, still safe with WAL
    cursor.close()


def get_engine() -> Engine:
    """Create SQLAlchemy engine."""
    config = get_config()
    db_url = f"sqlite:///{config.db_path}"
    return create_engine(
        db_url,
        echo=False,
        pool_pre_ping=True,
        connect_args={"check_same_thread": False, "timeout": 30},
    )


# Thread-safe initialization
_init_lock = threading.Lock()
_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def init_db() -> Engine:
    """Initialize database and create tables.

    Thread-safe initialization using double-checked locking pattern.
    """
    global _engine, _SessionFactory

    # Fast path: already initialized
    if _engine is not None and _SessionFactory is not None:
        return _engine

    with _init_lock:
        # Double-check after acquiring lock
        if _engine is not None and _SessionFactory is not None:
            return _engine

        _engine = get_engine()
        _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False)

        # Import models to register them
        from curator_agent.core.models import Base

        # Create all tables
        Base.metadata.create_all(_engine)

        logger.info("Database initialized at %s", get_config().db_path)

        return _engine


def get_session() -> Session:
    """Get a new database session.

    Thread-safe session creation with lazy initialization.
    """
    global _SessionFactory

    if _SessionFactory is None:
        with _init_lock:
            if _SessionFactory is None:
                init_db()

    return _SessionFactory()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations.

    Raises:
        DatabaseError: When a database operation fails
    """
    session = get_session()
    try:
        yield session
        session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        logger.error("Database error during transaction: %s", e)
        raise DatabaseError(
            f"Database transaction failed: {e}",
            recovery_hint="Check database connection and retry",
        ) from e
    except OSError as e:
        session.rollback()
        logger.error("OS error during database operation: %s", e)
        raise DatabaseError(
            f"Database I/O error: {e}",
            context={"error_type": "os_error"},
            recovery_hint="Check disk space and file permissions",
        ) from e
    finally:
        session.close()


def close_db() -> None:
    """Close the database connection.

    Thread-safe cleanup of database resources.
    """
    global _engine, _SessionFactory

    with _init_lock:
        if _engine:
            _engine.dispose()
            _engine = None
            _SessionFactory = None
            logger.info("Database connection closed")


def ensure_schema_current() -> None:
    """Ensure database schema is up to date.

    Runs any pending migrations and backfills normalized fields.
    Call this on application startup.
    """
    from curator_agent.migrations.runner import run_migrations, get_pending_migrations

    pending = get_pending_migrations()
    if pending:
        logger.info("Found %d pending migrations: %s", len(pending), pending)
        run_migrations()

    # Backfill normalized fields for any existing records
    _backfill_normalized_fields()


def _backfill_normalized_fields() -> None:
    """Backfill normalized_title and normalized_url for existing opportunities."""
    from curator_agent.core.repositories.opportunities import OpportunityRepository

    with session_scope() as session:
        repo = OpportunityRepository(session)
        updated = repo.backfill_normalized_fields()
        if updated > 0:
            logger.info("Backfilled normalized fields for %d opportunities", updated)
