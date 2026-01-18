"""Repository for Opportunity CRUD operations."""

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from curator_agent.core.audit import log_create, log_delete, log_update
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Opportunity

logger = get_logger("core.repositories.opportunities")


class OpportunityRepository:
    """Repository for Opportunity operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, opportunity_id: str) -> Optional[Opportunity]:
        """Get opportunity by ID."""
        return self.session.get(Opportunity, opportunity_id)

    def get_by_notion_id(self, notion_id: str) -> Optional[Opportunity]:
        """Get opportunity by Notion ID."""
        stmt = select(Opportunity).where(Opportunity.notion_id == notion_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        types: Optional[list[str]] = None,
        statuses: Optional[list[str]] = None,
        min_relevance: Optional[float] = None,
        deadline_before: Optional[datetime] = None,
        deadline_after: Optional[datetime] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Opportunity]:
        """Get opportunities with optional filters."""
        stmt = select(Opportunity)

        conditions = []

        if types:
            conditions.append(Opportunity.type.in_(types))

        if statuses:
            conditions.append(Opportunity.status.in_(statuses))

        if min_relevance is not None:
            conditions.append(Opportunity.relevance_score >= min_relevance)

        if deadline_before:
            conditions.append(Opportunity.deadline <= deadline_before)

        if deadline_after:
            conditions.append(Opportunity.deadline >= deadline_after)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Order by deadline (nulls last), then relevance
        stmt = stmt.order_by(
            Opportunity.deadline.is_(None),
            Opportunity.deadline.asc(),
            Opportunity.relevance_score.desc(),
        )

        if limit:
            stmt = stmt.limit(limit).offset(offset)

        return list(self.session.execute(stmt).scalars().all())

    def get_by_deadline_range(
        self, start: datetime, end: datetime, exclude_statuses: Optional[list[str]] = None
    ) -> list[Opportunity]:
        """Get opportunities within a deadline range."""
        conditions = [
            Opportunity.deadline >= start,
            Opportunity.deadline <= end,
        ]

        if exclude_statuses:
            conditions.append(~Opportunity.status.in_(exclude_statuses))

        stmt = (
            select(Opportunity)
            .where(and_(*conditions))
            .order_by(Opportunity.deadline.asc())
        )

        return list(self.session.execute(stmt).scalars().all())

    def get_critical_deadlines(self, days: int = 7) -> list[Opportunity]:
        """Get opportunities with critical deadlines (within N days)."""
        from datetime import timedelta

        now = datetime.now()
        end = now + timedelta(days=days)

        return self.get_by_deadline_range(
            now, end, exclude_statuses=["dismissed", "applied"]
        )

    def get_unsynced(self) -> list[Opportunity]:
        """Get opportunities that need Notion sync."""
        stmt = select(Opportunity).where(
            or_(
                Opportunity.notion_synced_at.is_(None),
                Opportunity.updated_at > Opportunity.notion_synced_at,
            )
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_needs_verification(self, days_since_check: int = 7) -> list[Opportunity]:
        """Get opportunities that need URL verification."""
        from datetime import timedelta

        cutoff = datetime.now() - timedelta(days=days_since_check)

        stmt = select(Opportunity).where(
            or_(
                Opportunity.last_checked.is_(None),
                Opportunity.last_checked < cutoff,
            )
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_by_institution(self, institution_id: int) -> list[Opportunity]:
        """Get opportunities linked to an institution."""
        stmt = (
            select(Opportunity)
            .where(Opportunity.institution_id == institution_id)
            .order_by(Opportunity.deadline.asc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_by_event(self, event_id: int) -> list[Opportunity]:
        """Get opportunities linked to an event (e.g., open calls)."""
        stmt = (
            select(Opportunity)
            .where(Opportunity.event_id == event_id)
            .order_by(Opportunity.deadline.asc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def find_duplicates(
        self, title: str, org_name: Optional[str] = None, source_url: Optional[str] = None
    ) -> list[Opportunity]:
        """Find potential duplicate opportunities using indexed queries.

        Uses O(1) memory by querying the database directly instead of loading
        all opportunities into memory.
        """
        from curator_agent.utils.hashing import normalize_text
        from curator_agent.utils.url_normalizer import normalize_url

        # Normalize for comparison
        normalized_title = normalize_text(title)

        # Check for URL match first (strongest signal) - uses index
        if source_url:
            normalized_url_value = normalize_url(source_url)
            stmt = select(Opportunity).where(
                Opportunity.normalized_url == normalized_url_value
            )
            url_matches = list(self.session.execute(stmt).scalars().all())
            if url_matches:
                return url_matches

        # Check for normalized title match - uses index
        conditions = [Opportunity.normalized_title == normalized_title]

        # If org_name provided, also check for org match
        if org_name:
            normalized_org = normalize_text(org_name)
            # Match either: same title with matching org, or same title with no org
            stmt = select(Opportunity).where(
                and_(
                    Opportunity.normalized_title == normalized_title,
                    or_(
                        Opportunity.org_name.is_(None),
                        Opportunity.org_name.ilike(f"%{org_name}%"),
                    ),
                )
            )
        else:
            # Just match on title
            stmt = select(Opportunity).where(
                Opportunity.normalized_title == normalized_title
            )

        return list(self.session.execute(stmt).scalars().all())

    def create(self, opportunity: Opportunity) -> Opportunity:
        """Create a new opportunity with normalized fields for deduplication."""
        from curator_agent.utils.hashing import normalize_text
        from curator_agent.utils.url_normalizer import normalize_url

        # Auto-populate normalized fields for indexing
        if opportunity.title and not opportunity.normalized_title:
            opportunity.normalized_title = normalize_text(opportunity.title)
        if opportunity.source_url and not opportunity.normalized_url:
            opportunity.normalized_url = normalize_url(opportunity.source_url)

        self.session.add(opportunity)
        self.session.flush()

        logger.debug(
            "Opportunity created",
            extra={"extra_data": {"id": opportunity.id, "title": opportunity.title}},
        )
        log_create("opportunity", opportunity.id, {"title": opportunity.title, "type": opportunity.type})
        return opportunity

    def update(self, opportunity: Opportunity) -> Opportunity:
        """Update an existing opportunity with normalized fields."""
        from curator_agent.utils.hashing import normalize_text
        from curator_agent.utils.url_normalizer import normalize_url

        # Update normalized fields if source changed
        if opportunity.title:
            opportunity.normalized_title = normalize_text(opportunity.title)
        if opportunity.source_url:
            opportunity.normalized_url = normalize_url(opportunity.source_url)

        opportunity.updated_at = datetime.now()
        self.session.flush()

        logger.debug(
            "Opportunity updated",
            extra={"extra_data": {"id": opportunity.id, "title": opportunity.title}},
        )
        return opportunity

    def backfill_normalized_fields(self) -> int:
        """Backfill normalized_title and normalized_url for existing opportunities.

        Returns the number of updated records.
        """
        from curator_agent.utils.hashing import normalize_text
        from curator_agent.utils.url_normalizer import normalize_url

        # Get all opportunities missing normalized fields
        stmt = select(Opportunity).where(
            or_(
                Opportunity.normalized_title.is_(None),
                Opportunity.normalized_url.is_(None),
            )
        )
        opportunities = list(self.session.execute(stmt).scalars().all())

        updated = 0
        for opp in opportunities:
            changed = False
            if opp.title and not opp.normalized_title:
                opp.normalized_title = normalize_text(opp.title)
                changed = True
            if opp.source_url and not opp.normalized_url:
                opp.normalized_url = normalize_url(opp.source_url)
                changed = True
            if changed:
                updated += 1

        self.session.flush()
        return updated

    def delete(self, opportunity_id: str) -> bool:
        """Delete an opportunity."""
        opp = self.get_by_id(opportunity_id)
        if opp:
            self.session.delete(opp)
            logger.debug(
                "Opportunity deleted",
                extra={"extra_data": {"id": opportunity_id, "title": opp.title}},
            )
            log_delete("opportunity", opportunity_id, reason="User deleted")
            return True
        return False

    def count(self, status: Optional[str] = None, opp_type: Optional[str] = None) -> int:
        """Count opportunities."""
        from sqlalchemy import func

        stmt = select(func.count(Opportunity.id))

        conditions = []
        if status:
            conditions.append(Opportunity.status == status)
        if opp_type:
            conditions.append(Opportunity.type == opp_type)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        return self.session.execute(stmt).scalar() or 0

    def get_types(self) -> list[str]:
        """Get all distinct opportunity types."""
        from sqlalchemy import distinct

        stmt = select(distinct(Opportunity.type)).where(Opportunity.type.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]

    def bulk_create(self, opportunities: list[Opportunity]) -> list[Opportunity]:
        """Create multiple opportunities."""
        self.session.add_all(opportunities)
        self.session.flush()
        return opportunities

    def count_by_type(self, opp_type: str) -> int:
        """Count opportunities by type."""
        from sqlalchemy import func

        stmt = select(func.count(Opportunity.id)).where(Opportunity.type == opp_type)
        return self.session.execute(stmt).scalar() or 0

    def delete_by_type(self, opp_type: str) -> int:
        """Delete all opportunities of a given type. Returns count of deleted."""
        from sqlalchemy import delete

        stmt = delete(Opportunity).where(Opportunity.type == opp_type)
        result = self.session.execute(stmt)
        return result.rowcount

    def delete_all(self) -> int:
        """Delete all opportunities. Returns count of deleted."""
        from sqlalchemy import delete

        stmt = delete(Opportunity)
        result = self.session.execute(stmt)
        return result.rowcount
