"""Deadline tracking and alert categorization service.

Urgency levels:
- CRITICAL (<=7 days): Immediate attention
- URGENT (8-14 days): Prepare materials
- UPCOMING (15-30 days): Plan submission
- TRACKED (31-90 days): Monitor for updates
- FUTURE (>90 days): Long-term tracking
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from curator_agent.core.models import Opportunity, Application
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.utils.date_parser import (
    days_until,
    get_deadline_urgency,
    format_relative_date,
)


@dataclass
class DeadlineAlert:
    """An alert for an upcoming deadline."""

    id: str
    title: str
    organization: Optional[str]
    deadline: date
    days_remaining: int
    urgency: str  # CRITICAL, URGENT, UPCOMING, TRACKED, FUTURE
    opp_type: str
    relevance_score: float
    source_url: Optional[str]
    is_application: bool = False

    @property
    def urgency_emoji(self) -> str:
        """Get emoji for urgency level."""
        return {
            "CRITICAL": "🔴",
            "URGENT": "🟠",
            "UPCOMING": "🟡",
            "TRACKED": "🟢",
            "FUTURE": "⚪",
            "PASSED": "⚫",
            "NONE": "⚪",
        }.get(self.urgency, "⚪")


@dataclass
class DeadlineSummary:
    """Summary of deadline status."""

    critical: list[DeadlineAlert]
    urgent: list[DeadlineAlert]
    upcoming: list[DeadlineAlert]
    tracked: list[DeadlineAlert]

    @property
    def total_alerts(self) -> int:
        """Total number of alerts across all urgency levels."""
        return len(self.critical) + len(self.urgent) + len(self.upcoming) + len(self.tracked)

    @property
    def has_critical(self) -> bool:
        """Check if there are any critical deadlines."""
        return len(self.critical) > 0


class DeadlineTracker:
    """Service for tracking and alerting on deadlines."""

    def __init__(self, session: Session):
        self.session = session
        self.opp_repo = OpportunityRepository(session)
        self.app_repo = ApplicationRepository(session)

    def get_deadline_alerts(
        self,
        days_ahead: int = 90,
        include_applications: bool = True,
        min_relevance: Optional[float] = None,
        exclude_dismissed: bool = True,
    ) -> DeadlineSummary:
        """Get all deadline alerts grouped by urgency.

        Args:
            days_ahead: How many days ahead to look
            include_applications: Include tracked applications
            min_relevance: Minimum relevance score filter
            exclude_dismissed: Exclude dismissed opportunities

        Returns:
            DeadlineSummary with alerts grouped by urgency
        """
        today = date.today()
        end_date = today + timedelta(days=days_ahead)

        alerts = []

        # Get opportunities with deadlines
        exclude_statuses = ["dismissed"] if exclude_dismissed else None
        opportunities = self.opp_repo.get_by_deadline_range(
            datetime.combine(today, datetime.min.time()),
            datetime.combine(end_date, datetime.max.time()),
            exclude_statuses=exclude_statuses,
        )

        for opp in opportunities:
            if min_relevance and opp.relevance_score < min_relevance:
                continue

            if opp.deadline:
                deadline_date = opp.deadline.date() if isinstance(opp.deadline, datetime) else opp.deadline
                days = (deadline_date - today).days
                urgency = get_deadline_urgency(deadline_date)

                alerts.append(
                    DeadlineAlert(
                        id=opp.id,
                        title=opp.title,
                        organization=opp.org_name,
                        deadline=deadline_date,
                        days_remaining=days,
                        urgency=urgency,
                        opp_type=opp.type,
                        relevance_score=opp.relevance_score,
                        source_url=opp.source_url,
                        is_application=False,
                    )
                )

        # Get applications with deadlines
        if include_applications:
            active_apps = self.app_repo.get_active()
            for app in active_apps:
                if app.deadline:
                    deadline_date = app.deadline.date() if isinstance(app.deadline, datetime) else app.deadline
                    if today <= deadline_date <= end_date:
                        days = (deadline_date - today).days
                        urgency = get_deadline_urgency(deadline_date)

                        # Get linked opportunity info if available
                        opp_type = "application"
                        relevance = 1.0  # Applications are always high priority
                        source_url = app.portal_url

                        if app.opportunity:
                            opp_type = app.opportunity.type
                            relevance = app.opportunity.relevance_score
                            source_url = source_url or app.opportunity.source_url

                        alerts.append(
                            DeadlineAlert(
                                id=str(app.id),
                                title=app.opportunity_name or "Unknown Application",
                                organization=app.organization,
                                deadline=deadline_date,
                                days_remaining=days,
                                urgency=urgency,
                                opp_type=opp_type,
                                relevance_score=relevance,
                                source_url=source_url,
                                is_application=True,
                            )
                        )

        # Sort by deadline
        alerts.sort(key=lambda a: (a.deadline, -a.relevance_score))

        # Group by urgency
        critical = [a for a in alerts if a.urgency == "CRITICAL"]
        urgent = [a for a in alerts if a.urgency == "URGENT"]
        upcoming = [a for a in alerts if a.urgency == "UPCOMING"]
        tracked = [a for a in alerts if a.urgency == "TRACKED"]

        return DeadlineSummary(
            critical=critical,
            urgent=urgent,
            upcoming=upcoming,
            tracked=tracked,
        )

    def get_critical_alerts(self, days: int = 7) -> list[DeadlineAlert]:
        """Get only critical deadline alerts (within N days)."""
        summary = self.get_deadline_alerts(days_ahead=days)
        return summary.critical

    def get_today_alerts(self) -> list[DeadlineAlert]:
        """Get deadlines due today."""
        today = date.today()
        summary = self.get_deadline_alerts(days_ahead=1)
        return [a for a in summary.critical if a.deadline == today]

    def format_alert_message(self, alert: DeadlineAlert) -> str:
        """Format an alert as a notification message."""
        relative = format_relative_date(alert.deadline)
        prefix = "📝 APPLICATION" if alert.is_application else alert.opp_type.upper()

        return (
            f"{alert.urgency_emoji} {prefix}: {alert.title}\n"
            f"   {alert.organization or 'Unknown'} - {relative}\n"
            f"   Deadline: {alert.deadline.strftime('%B %d, %Y')}"
        )

    def format_summary_message(self, summary: DeadlineSummary) -> str:
        """Format a summary as a notification message."""
        lines = ["📅 DEADLINE SUMMARY", "=" * 40]

        if summary.has_critical:
            lines.append(f"\n🔴 CRITICAL ({len(summary.critical)} items)")
            for alert in summary.critical[:5]:
                lines.append(f"   • {alert.title} - {format_relative_date(alert.deadline)}")
            if len(summary.critical) > 5:
                lines.append(f"   ... and {len(summary.critical) - 5} more")

        if summary.urgent:
            lines.append(f"\n🟠 URGENT ({len(summary.urgent)} items)")
            for alert in summary.urgent[:3]:
                lines.append(f"   • {alert.title} - {format_relative_date(alert.deadline)}")

        if summary.upcoming:
            lines.append(f"\n🟡 UPCOMING ({len(summary.upcoming)} items)")

        if summary.tracked:
            lines.append(f"\n🟢 TRACKED ({len(summary.tracked)} items)")

        lines.append(f"\nTotal: {summary.total_alerts} deadlines tracked")

        return "\n".join(lines)


def check_deadline_alerts(session: Session, days_ahead: int = 90) -> DeadlineSummary:
    """Convenience function to check deadline alerts.

    Args:
        session: Database session
        days_ahead: How many days ahead to look

    Returns:
        DeadlineSummary with all alerts
    """
    tracker = DeadlineTracker(session)
    return tracker.get_deadline_alerts(days_ahead=days_ahead)
