"""Deadline alerts background job."""

import logging
from typing import Optional

from curator_agent.core.database import session_scope
from curator_agent.core.services.deadline_tracker import DeadlineTracker, DeadlineSummary


logger = logging.getLogger(__name__)

# Callback for notifications (set by UI)
_notification_callback: Optional[callable] = None


def set_notification_callback(callback: callable) -> None:
    """Set callback for sending notifications.

    Args:
        callback: Function(title: str, message: str, urgency: str)
    """
    global _notification_callback
    _notification_callback = callback


def run_deadline_alerts() -> DeadlineSummary:
    """Run deadline alerts check.

    Checks for critical and urgent deadlines and sends notifications.

    Returns:
        DeadlineSummary with results
    """
    logger.info("Running deadline alerts check")

    with session_scope() as session:
        tracker = DeadlineTracker(session)
        summary = tracker.get_deadline_alerts(days_ahead=30)

        # Send notifications for critical items
        if summary.has_critical:
            _send_notifications(summary)

        logger.info(
            "Deadline check complete: %d critical, %d urgent, %d upcoming",
            len(summary.critical),
            len(summary.urgent),
            len(summary.upcoming),
        )

        return summary


def _send_notifications(summary: DeadlineSummary) -> None:
    """Send notifications for critical deadlines."""
    if not _notification_callback:
        return

    # Single notification for critical deadlines
    if summary.critical:
        count = len(summary.critical)
        first = summary.critical[0]

        title = f"🔴 {count} Critical Deadline{'s' if count > 1 else ''}"
        message = f"{first.title}"
        if count > 1:
            message += f" and {count - 1} more"

        _notification_callback(title, message, "critical")
