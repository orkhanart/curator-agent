"""Repository for Institution CRUD operations."""

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from curator_agent.core.audit import log_create, log_delete, log_update
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Institution

logger = get_logger("core.repositories.institutions")


class InstitutionRepository:
    """Repository for Institution operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, institution_id: int) -> Optional[Institution]:
        """Get institution by ID."""
        return self.session.get(Institution, institution_id)

    def get_by_notion_id(self, notion_id: str) -> Optional[Institution]:
        """Get institution by Notion ID."""
        stmt = select(Institution).where(Institution.notion_id == notion_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_name(self, name: str) -> Optional[Institution]:
        """Get institution by exact name match."""
        stmt = select(Institution).where(Institution.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        types: Optional[list[str]] = None,
        statuses: Optional[list[str]] = None,
        countries: Optional[list[str]] = None,
        min_relevance: Optional[float] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Institution]:
        """Get institutions with optional filters."""
        stmt = select(Institution)

        conditions = []

        if types:
            conditions.append(Institution.type.in_(types))

        if statuses:
            conditions.append(Institution.status.in_(statuses))

        if countries:
            conditions.append(Institution.country.in_(countries))

        if min_relevance is not None:
            conditions.append(Institution.relevance_score >= min_relevance)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Order by relevance, then name
        stmt = stmt.order_by(
            Institution.relevance_score.desc(),
            Institution.name.asc(),
        )

        if limit:
            stmt = stmt.limit(limit).offset(offset)

        return list(self.session.execute(stmt).scalars().all())

    def find_by_name_fuzzy(self, name: str) -> list[Institution]:
        """Find institutions with similar names (for deduplication)."""
        # Use LIKE for simple fuzzy match
        stmt = select(Institution).where(
            Institution.name.ilike(f"%{name}%")
        )
        return list(self.session.execute(stmt).scalars().all())

    def create(self, institution: Institution) -> Institution:
        """Create a new institution."""
        self.session.add(institution)
        self.session.flush()

        logger.debug(
            "Institution created",
            extra={"extra_data": {"id": institution.id, "name": institution.name}},
        )
        log_create("institution", str(institution.id), {"name": institution.name, "type": institution.type})
        return institution

    def update(self, institution: Institution) -> Institution:
        """Update an existing institution."""
        institution.updated_at = datetime.now()
        self.session.flush()

        logger.debug(
            "Institution updated",
            extra={"extra_data": {"id": institution.id, "name": institution.name}},
        )
        log_update("institution", str(institution.id), {"name": institution.name})
        return institution

    def delete(self, institution_id: int) -> bool:
        """Delete an institution."""
        inst = self.get_by_id(institution_id)
        if inst:
            self.session.delete(inst)
            logger.debug(
                "Institution deleted",
                extra={"extra_data": {"id": institution_id, "name": inst.name}},
            )
            log_delete("institution", str(institution_id), reason="User deleted")
            return True
        return False

    def count(self, status: Optional[str] = None, inst_type: Optional[str] = None) -> int:
        """Count institutions."""
        from sqlalchemy import func

        stmt = select(func.count(Institution.id))

        conditions = []
        if status:
            conditions.append(Institution.status == status)
        if inst_type:
            conditions.append(Institution.type == inst_type)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        return self.session.execute(stmt).scalar() or 0

    def get_types(self) -> list[str]:
        """Get all distinct institution types."""
        from sqlalchemy import distinct

        stmt = select(distinct(Institution.type)).where(Institution.type.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]

    def get_countries(self) -> list[str]:
        """Get all distinct countries."""
        from sqlalchemy import distinct

        stmt = select(distinct(Institution.country)).where(Institution.country.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]

    def bulk_create(self, institutions: list[Institution]) -> list[Institution]:
        """Create multiple institutions."""
        self.session.add_all(institutions)
        self.session.flush()
        return institutions

    def create_opportunity(
        self,
        institution: Institution,
        title: str,
        opp_type: str = "residency",
        deadline: Optional[datetime] = None,
        description: Optional[str] = None,
        source_url: Optional[str] = None,
        **kwargs,
    ) -> "Opportunity":
        """Create an Opportunity linked to this Institution.

        Use this for residencies, grants, or other opportunities offered by an institution.

        Args:
            institution: The parent Institution
            title: Opportunity title (e.g., "MoMA Artist Residency 2026")
            opp_type: Type of opportunity (residency, grant, award, etc.)
            deadline: Application deadline
            description: Opportunity description
            source_url: URL to the application page
            **kwargs: Additional Opportunity fields

        Returns:
            The created Opportunity
        """
        from curator_agent.core.models import Opportunity
        from curator_agent.utils.hashing import get_hash

        # Generate opportunity ID
        opp_id = get_hash(f"{institution.name}:{title}")[:8]

        opportunity = Opportunity(
            id=opp_id,
            title=title,
            type=opp_type,
            org_name=institution.name,
            org_url=institution.website,
            org_location=f"{institution.city}, {institution.country}" if institution.city else institution.country,
            org_country=institution.country,
            deadline=deadline,
            description=description,
            source_url=source_url or institution.website,
            institution_id=institution.id,
            relevance_score=institution.relevance_score,
            **kwargs,
        )

        self.session.add(opportunity)
        self.session.flush()

        logger.info(
            "Created opportunity for institution",
            extra={"extra_data": {"institution": institution.name, "opportunity": title}},
        )

        return opportunity
