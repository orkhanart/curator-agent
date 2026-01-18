"""Repository for Source and Directory CRUD operations."""

from datetime import datetime
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from curator_agent.core.models import Directory, Source


class SourceRepository:
    """Repository for Source operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, source_id: int) -> Optional[Source]:
        """Get source by ID."""
        return self.session.get(Source, source_id)

    def get_by_url(self, url: str) -> Optional[Source]:
        """Get source by URL."""
        from curator_agent.utils.url_normalizer import normalize_url

        normalized = normalize_url(url)
        stmt = select(Source).where(Source.url.ilike(f"%{normalized}%"))
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        category: Optional[str] = None,
        verified_only: bool = False,
        region: Optional[str] = None,
    ) -> list[Source]:
        """Get all sources with optional filters."""
        stmt = select(Source)

        conditions = []
        if category:
            conditions.append(Source.category == category)
        if verified_only:
            conditions.append(Source.verified == True)
        if region:
            conditions.append(Source.region.ilike(f"%{region}%"))

        if conditions:
            from sqlalchemy import and_

            stmt = stmt.where(and_(*conditions))

        stmt = stmt.order_by(Source.name.asc())
        return list(self.session.execute(stmt).scalars().all())

    def get_needs_verification(self, days_since_check: int = 30) -> list[Source]:
        """Get sources that need verification."""
        from datetime import timedelta

        cutoff = datetime.now() - timedelta(days=days_since_check)

        stmt = select(Source).where(
            or_(
                Source.last_verified.is_(None),
                Source.last_verified < cutoff,
            )
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_unsynced(self) -> list[Source]:
        """Get sources without Notion ID."""
        stmt = select(Source).where(Source.notion_id.is_(None))
        return list(self.session.execute(stmt).scalars().all())

    def create(self, source: Source) -> Source:
        """Create a new source."""
        self.session.add(source)
        self.session.flush()
        return source

    def update(self, source: Source) -> Source:
        """Update an existing source."""
        self.session.flush()
        return source

    def delete(self, source_id: int) -> bool:
        """Delete a source."""
        source = self.get_by_id(source_id)
        if source:
            self.session.delete(source)
            return True
        return False

    def count(self) -> int:
        """Count sources."""
        from sqlalchemy import func

        stmt = select(func.count(Source.id))
        return self.session.execute(stmt).scalar() or 0

    def get_categories(self) -> list[str]:
        """Get all distinct categories."""
        from sqlalchemy import distinct

        stmt = select(distinct(Source.category)).where(Source.category.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]


class DirectoryRepository:
    """Repository for Directory operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, directory_id: int) -> Optional[Directory]:
        """Get directory by ID."""
        return self.session.get(Directory, directory_id)

    def get_by_url(self, url: str) -> Optional[Directory]:
        """Get directory by URL."""
        from curator_agent.utils.url_normalizer import normalize_url

        normalized = normalize_url(url)
        stmt = select(Directory).where(Directory.url.ilike(f"%{normalized}%"))
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        directory_type: Optional[str] = None,
        verified_only: bool = False,
    ) -> list[Directory]:
        """Get all directories with optional filters."""
        stmt = select(Directory)

        conditions = []
        if directory_type:
            conditions.append(Directory.type == directory_type)
        if verified_only:
            conditions.append(Directory.verified == True)

        if conditions:
            from sqlalchemy import and_

            stmt = stmt.where(and_(*conditions))

        stmt = stmt.order_by(Directory.name.asc())
        return list(self.session.execute(stmt).scalars().all())

    def create(self, directory: Directory) -> Directory:
        """Create a new directory."""
        self.session.add(directory)
        self.session.flush()
        return directory

    def update(self, directory: Directory) -> Directory:
        """Update an existing directory."""
        self.session.flush()
        return directory

    def delete(self, directory_id: int) -> bool:
        """Delete a directory."""
        directory = self.get_by_id(directory_id)
        if directory:
            self.session.delete(directory)
            return True
        return False

    def count(self) -> int:
        """Count directories."""
        from sqlalchemy import func

        stmt = select(func.count(Directory.id))
        return self.session.execute(stmt).scalar() or 0
