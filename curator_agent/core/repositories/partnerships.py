"""Repository for Partnership CRUD operations."""

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from curator_agent.core.audit import log_create, log_delete, log_update
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Partnership

logger = get_logger("core.repositories.partnerships")


class PartnershipRepository:
    """Repository for Partnership operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, partnership_id: int) -> Optional[Partnership]:
        """Get partnership by ID."""
        return self.session.get(Partnership, partnership_id)

    def get_by_notion_id(self, notion_id: str) -> Optional[Partnership]:
        """Get partnership by Notion ID."""
        stmt = select(Partnership).where(Partnership.notion_id == notion_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_name(self, name: str) -> Optional[Partnership]:
        """Get partnership by exact name match."""
        stmt = select(Partnership).where(Partnership.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        types: Optional[list[str]] = None,
        statuses: Optional[list[str]] = None,
        min_relevance: Optional[float] = None,
        has_application: Optional[bool] = None,
        deadline_before: Optional[datetime] = None,
        deadline_after: Optional[datetime] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Partnership]:
        """Get partnerships with optional filters."""
        stmt = select(Partnership)

        conditions = []

        if types:
            conditions.append(Partnership.type.in_(types))

        if statuses:
            conditions.append(Partnership.status.in_(statuses))

        if min_relevance is not None:
            conditions.append(Partnership.relevance_score >= min_relevance)

        if has_application is not None:
            conditions.append(Partnership.has_application == has_application)

        if deadline_before:
            conditions.append(Partnership.deadline <= deadline_before)

        if deadline_after:
            conditions.append(Partnership.deadline >= deadline_after)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Order by deadline (nulls last), then relevance
        stmt = stmt.order_by(
            Partnership.deadline.is_(None),
            Partnership.deadline.asc(),
            Partnership.relevance_score.desc(),
        )

        if limit:
            stmt = stmt.limit(limit).offset(offset)

        return list(self.session.execute(stmt).scalars().all())

    def get_with_deadlines(self, days: int = 90) -> list[Partnership]:
        """Get partnerships with upcoming deadlines."""
        now = datetime.now()
        end = now + timedelta(days=days)

        stmt = (
            select(Partnership)
            .where(
                and_(
                    Partnership.has_application == True,
                    Partnership.deadline >= now,
                    Partnership.deadline <= end,
                    ~Partnership.status.in_(["applied", "completed"]),
                )
            )
            .order_by(Partnership.deadline.asc())
        )

        return list(self.session.execute(stmt).scalars().all())

    def get_rolling(self) -> list[Partnership]:
        """Get partnerships with rolling applications."""
        stmt = (
            select(Partnership)
            .where(
                and_(
                    Partnership.has_application == True,
                    Partnership.is_rolling == True,
                    ~Partnership.status.in_(["applied", "completed"]),
                )
            )
            .order_by(Partnership.relevance_score.desc())
        )

        return list(self.session.execute(stmt).scalars().all())

    def find_by_organization(self, organization: str) -> list[Partnership]:
        """Find partnerships by organization name."""
        stmt = select(Partnership).where(
            Partnership.organization.ilike(f"%{organization}%")
        )
        return list(self.session.execute(stmt).scalars().all())

    def create(self, partnership: Partnership) -> Partnership:
        """Create a new partnership."""
        self.session.add(partnership)
        self.session.flush()

        logger.debug(
            "Partnership created",
            extra={"extra_data": {"id": partnership.id, "name": partnership.name}},
        )
        log_create("partnership", str(partnership.id), {"name": partnership.name, "type": partnership.type})
        return partnership

    def update(self, partnership: Partnership) -> Partnership:
        """Update an existing partnership."""
        partnership.updated_at = datetime.now()
        self.session.flush()

        logger.debug(
            "Partnership updated",
            extra={"extra_data": {"id": partnership.id, "name": partnership.name}},
        )
        log_update("partnership", str(partnership.id), {"name": partnership.name})
        return partnership

    def delete(self, partnership_id: int) -> bool:
        """Delete a partnership."""
        partnership = self.get_by_id(partnership_id)
        if partnership:
            self.session.delete(partnership)
            logger.debug(
                "Partnership deleted",
                extra={"extra_data": {"id": partnership_id, "name": partnership.name}},
            )
            log_delete("partnership", str(partnership_id), reason="User deleted")
            return True
        return False

    def count(self, status: Optional[str] = None, partner_type: Optional[str] = None) -> int:
        """Count partnerships."""
        from sqlalchemy import func

        stmt = select(func.count(Partnership.id))

        conditions = []
        if status:
            conditions.append(Partnership.status == status)
        if partner_type:
            conditions.append(Partnership.type == partner_type)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        return self.session.execute(stmt).scalar() or 0

    def get_types(self) -> list[str]:
        """Get all distinct partnership types."""
        from sqlalchemy import distinct

        stmt = select(distinct(Partnership.type)).where(Partnership.type.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]

    def bulk_create(self, partnerships: list[Partnership]) -> list[Partnership]:
        """Create multiple partnerships."""
        self.session.add_all(partnerships)
        self.session.flush()
        return partnerships
