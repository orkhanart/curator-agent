"""Repository for Application CRUD operations."""

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from curator_agent.core.models import Application


class ApplicationRepository:
    """Repository for Application operations."""

    # Status workflow
    STATUSES = [
        "researching",
        "preparing",
        "submitted",
        "waiting",
        "accepted",
        "rejected",
        "waitlisted",
    ]

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, application_id: int) -> Optional[Application]:
        """Get application by ID."""
        return self.session.get(Application, application_id)

    def get_by_opportunity_id(self, opportunity_id: str) -> Optional[Application]:
        """Get application by opportunity ID."""
        stmt = select(Application).where(Application.opportunity_id == opportunity_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        statuses: Optional[list[str]] = None,
        deadline_before: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> list[Application]:
        """Get all applications with optional filters."""
        stmt = select(Application)

        conditions = []
        if statuses:
            conditions.append(Application.status.in_(statuses))
        if deadline_before:
            conditions.append(Application.deadline <= deadline_before)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        stmt = stmt.order_by(
            Application.deadline.is_(None),
            Application.deadline.asc(),
        )

        if limit:
            stmt = stmt.limit(limit)

        return list(self.session.execute(stmt).scalars().all())

    def get_active(self) -> list[Application]:
        """Get active applications (not accepted/rejected/waitlisted)."""
        active_statuses = ["researching", "preparing", "submitted", "waiting"]
        return self.get_all(statuses=active_statuses)

    def get_by_status(self, status: str) -> list[Application]:
        """Get applications by status."""
        return self.get_all(statuses=[status])

    def get_upcoming_deadlines(self, days: int = 14) -> list[Application]:
        """Get applications with upcoming deadlines."""
        from datetime import timedelta

        deadline = datetime.now() + timedelta(days=days)
        return self.get_all(
            statuses=["researching", "preparing"],
            deadline_before=deadline,
        )

    def create(self, application: Application) -> Application:
        """Create a new application."""
        self.session.add(application)
        self.session.flush()
        return application

    def update(self, application: Application) -> Application:
        """Update an existing application."""
        application.updated_at = datetime.now()
        self.session.flush()
        return application

    def update_status(self, application_id: int, status: str) -> Optional[Application]:
        """Update application status."""
        if status not in self.STATUSES:
            raise ValueError(f"Invalid status: {status}. Must be one of {self.STATUSES}")

        app = self.get_by_id(application_id)
        if app:
            app.status = status
            if status == "submitted" and app.submitted_date is None:
                app.submitted_date = datetime.now()
            return self.update(app)
        return None

    def delete(self, application_id: int) -> bool:
        """Delete an application."""
        app = self.get_by_id(application_id)
        if app:
            self.session.delete(app)
            return True
        return False

    def count(self, status: Optional[str] = None) -> int:
        """Count applications."""
        from sqlalchemy import func

        stmt = select(func.count(Application.id))
        if status:
            stmt = stmt.where(Application.status == status)
        return self.session.execute(stmt).scalar() or 0

    def get_stats(self) -> dict[str, int]:
        """Get application statistics by status."""
        return {status: self.count(status) for status in self.STATUSES}
