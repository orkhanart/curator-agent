"""Notion sync background job."""

import logging
from typing import Optional

from curator_agent.core.database import session_scope
from curator_agent.sync.notion_sync import NotionSync


logger = logging.getLogger(__name__)

# Callback for sync status updates
_sync_callback: Optional[callable] = None


def set_sync_callback(callback: callable) -> None:
    """Set callback for sync status updates.

    Args:
        callback: Function(status: str, details: dict)
    """
    global _sync_callback
    _sync_callback = callback


def run_notion_sync() -> dict:
    """Run Notion sync.

    Performs bidirectional sync with Notion databases.

    Returns:
        Dict of sync results by entity type
    """
    logger.info("Running Notion sync")

    _notify_status("in_progress", {"message": "Starting sync..."})

    try:
        with session_scope() as session:
            sync = NotionSync(session)

            if not sync.is_configured():
                logger.warning("Notion not configured, skipping sync")
                _notify_status("skipped", {"message": "Notion not configured"})
                return {}

            results = sync.sync_all()

            # Summarize results
            total_pushed = sum(r.pushed for r in results.values())
            total_pulled = sum(r.pulled for r in results.values())
            total_errors = sum(r.errors for r in results.values())

            logger.info(
                "Notion sync complete: %d pushed, %d pulled, %d errors",
                total_pushed,
                total_pulled,
                total_errors,
            )

            _notify_status(
                "complete",
                {
                    "pushed": total_pushed,
                    "pulled": total_pulled,
                    "errors": total_errors,
                },
            )

            return {k: _stats_to_dict(v) for k, v in results.items()}

    except Exception as e:
        logger.exception("Notion sync failed")
        _notify_status("error", {"message": str(e)})
        return {"error": str(e)}


def _stats_to_dict(stats) -> dict:
    """Convert SyncStats to dict."""
    return {
        "pushed": stats.pushed,
        "pulled": stats.pulled,
        "created": stats.created,
        "updated": stats.updated,
        "skipped": stats.skipped,
        "errors": stats.errors,
    }


def _notify_status(status: str, details: dict) -> None:
    """Notify sync status via callback."""
    if _sync_callback:
        _sync_callback(status, details)
