"""Repository for Event CRUD operations."""

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from curator_agent.core.audit import log_create, log_delete, log_update
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Event

logger = get_logger("core.repositories.events")


class EventRepository:
    """Repository for Event operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, event_id: int) -> Optional[Event]:
        """Get event by ID."""
        return self.session.get(Event, event_id)

    def get_by_notion_id(self, notion_id: str) -> Optional[Event]:
        """Get event by Notion ID."""
        stmt = select(Event).where(Event.notion_id == notion_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_name(self, name: str) -> Optional[Event]:
        """Get event by exact name match."""
        stmt = select(Event).where(Event.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        types: Optional[list[str]] = None,
        statuses: Optional[list[str]] = None,
        countries: Optional[list[str]] = None,
        min_relevance: Optional[float] = None,
        start_after: Optional[datetime] = None,
        start_before: Optional[datetime] = None,
        has_open_call: Optional[bool] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Event]:
        """Get events with optional filters."""
        stmt = select(Event)

        conditions = []

        if types:
            conditions.append(Event.type.in_(types))

        if statuses:
            conditions.append(Event.status.in_(statuses))

        if countries:
            conditions.append(Event.country.in_(countries))

        if min_relevance is not None:
            conditions.append(Event.relevance_score >= min_relevance)

        if start_after:
            conditions.append(Event.start_date >= start_after)

        if start_before:
            conditions.append(Event.start_date <= start_before)

        if has_open_call is not None:
            conditions.append(Event.has_open_call == has_open_call)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Order by start date (nulls last), then relevance
        stmt = stmt.order_by(
            Event.start_date.is_(None),
            Event.start_date.asc(),
            Event.relevance_score.desc(),
        )

        if limit:
            stmt = stmt.limit(limit).offset(offset)

        return list(self.session.execute(stmt).scalars().all())

    def get_upcoming(self, days: int = 90) -> list[Event]:
        """Get upcoming events within N days."""
        now = datetime.now()
        end = now + timedelta(days=days)

        stmt = (
            select(Event)
            .where(
                and_(
                    Event.start_date >= now,
                    Event.start_date <= end,
                    ~Event.status.in_(["archived"]),
                )
            )
            .order_by(Event.start_date.asc())
        )

        return list(self.session.execute(stmt).scalars().all())

    def get_with_open_calls(self) -> list[Event]:
        """Get events with active open calls."""
        now = datetime.now()

        stmt = (
            select(Event)
            .where(
                and_(
                    Event.has_open_call == True,
                    or_(
                        Event.open_call_deadline.is_(None),
                        Event.open_call_deadline >= now,
                    ),
                )
            )
            .order_by(Event.open_call_deadline.asc())
        )

        return list(self.session.execute(stmt).scalars().all())

    def get_by_institution(self, institution_id: int) -> list[Event]:
        """Get events hosted by an institution."""
        stmt = (
            select(Event)
            .where(Event.institution_id == institution_id)
            .order_by(Event.start_date.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def find_duplicates(self, name: str, start_date: Optional[datetime] = None) -> list[Event]:
        """Find potential duplicate events."""
        conditions = [Event.name.ilike(f"%{name}%")]

        if start_date:
            # Allow 7-day window for date matching
            window_start = start_date - timedelta(days=7)
            window_end = start_date + timedelta(days=7)
            conditions.append(
                and_(
                    Event.start_date >= window_start,
                    Event.start_date <= window_end,
                )
            )

        stmt = select(Event).where(and_(*conditions))
        return list(self.session.execute(stmt).scalars().all())

    def create(self, event: Event) -> Event:
        """Create a new event."""
        self.session.add(event)
        self.session.flush()

        logger.debug(
            "Event created",
            extra={"extra_data": {"id": event.id, "name": event.name}},
        )
        log_create("event", str(event.id), {"name": event.name, "type": event.type})
        return event

    def update(self, event: Event) -> Event:
        """Update an existing event."""
        event.updated_at = datetime.now()
        self.session.flush()

        logger.debug(
            "Event updated",
            extra={"extra_data": {"id": event.id, "name": event.name}},
        )
        log_update("event", str(event.id), {"name": event.name})
        return event

    def delete(self, event_id: int) -> bool:
        """Delete an event."""
        evt = self.get_by_id(event_id)
        if evt:
            self.session.delete(evt)
            logger.debug(
                "Event deleted",
                extra={"extra_data": {"id": event_id, "name": evt.name}},
            )
            log_delete("event", str(event_id), reason="User deleted")
            return True
        return False

    def count(self, status: Optional[str] = None, event_type: Optional[str] = None) -> int:
        """Count events."""
        from sqlalchemy import func

        stmt = select(func.count(Event.id))

        conditions = []
        if status:
            conditions.append(Event.status == status)
        if event_type:
            conditions.append(Event.type == event_type)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        return self.session.execute(stmt).scalar() or 0

    def get_types(self) -> list[str]:
        """Get all distinct event types."""
        from sqlalchemy import distinct

        stmt = select(distinct(Event.type)).where(Event.type.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]

    def bulk_create(self, events: list[Event]) -> list[Event]:
        """Create multiple events."""
        self.session.add_all(events)
        self.session.flush()
        return events

    def create_open_call_opportunity(
        self,
        event: Event,
        title: str,
        deadline: Optional[datetime] = None,
        description: Optional[str] = None,
        source_url: Optional[str] = None,
        **kwargs,
    ) -> "Opportunity":
        """Create an Opportunity linked to this Event's open call.

        This is the proper way to handle event open calls:
        1. Event exists in the directory (e.g., "Ars Electronica")
        2. When it announces an open call, create an Opportunity linked to it

        Args:
            event: The parent Event
            title: Opportunity title (e.g., "Ars Electronica 2026 Open Call")
            deadline: Application deadline
            description: Call description
            source_url: URL to the call page
            **kwargs: Additional Opportunity fields

        Returns:
            The created Opportunity
        """
        from curator_agent.core.models import Opportunity
        from curator_agent.utils.hashing import get_hash

        # Generate opportunity ID
        opp_id = get_hash(f"{event.name}:{title}")[:8]

        opportunity = Opportunity(
            id=opp_id,
            title=title,
            type="open_call",
            org_name=event.name,
            org_url=event.website,
            org_location=f"{event.city}, {event.country}" if event.city else event.country,
            org_country=event.country,
            deadline=deadline,
            description=description,
            source_url=source_url or event.website,
            event_id=event.id,
            relevance_score=event.relevance_score,
            **kwargs,
        )

        self.session.add(opportunity)

        # Update event flags
        event.has_open_call = True
        event.open_call_deadline = deadline

        self.session.flush()

        logger.info(
            "Created open call opportunity for event",
            extra={"extra_data": {"event": event.name, "opportunity": title}},
        )

        return opportunity
