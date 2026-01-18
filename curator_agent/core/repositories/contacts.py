"""Repository for Contact CRUD operations."""

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from curator_agent.core.audit import log_create, log_delete, log_update
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Contact

logger = get_logger("core.repositories.contacts")


class ContactRepository:
    """Repository for Contact operations."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, contact_id: int) -> Optional[Contact]:
        """Get contact by ID."""
        return self.session.get(Contact, contact_id)

    def get_by_notion_id(self, notion_id: str) -> Optional[Contact]:
        """Get contact by Notion ID."""
        stmt = select(Contact).where(Contact.notion_id == notion_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_name(self, name: str) -> Optional[Contact]:
        """Get contact by exact name match."""
        stmt = select(Contact).where(Contact.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_email(self, email: str) -> Optional[Contact]:
        """Get contact by email."""
        stmt = select(Contact).where(Contact.email == email)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(
        self,
        roles: Optional[list[str]] = None,
        statuses: Optional[list[str]] = None,
        locations: Optional[list[str]] = None,
        min_relevance: Optional[float] = None,
        institution_id: Optional[int] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Contact]:
        """Get contacts with optional filters."""
        stmt = select(Contact)

        conditions = []

        if roles:
            conditions.append(Contact.role.in_(roles))

        if statuses:
            conditions.append(Contact.status.in_(statuses))

        if locations:
            conditions.append(Contact.location.in_(locations))

        if min_relevance is not None:
            conditions.append(Contact.relevance_score >= min_relevance)

        if institution_id is not None:
            conditions.append(Contact.institution_id == institution_id)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Order by relevance, then name
        stmt = stmt.order_by(
            Contact.relevance_score.desc(),
            Contact.name.asc(),
        )

        if limit:
            stmt = stmt.limit(limit).offset(offset)

        return list(self.session.execute(stmt).scalars().all())

    def get_by_institution(self, institution_id: int) -> list[Contact]:
        """Get contacts affiliated with an institution."""
        stmt = (
            select(Contact)
            .where(Contact.institution_id == institution_id)
            .order_by(Contact.name.asc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def find_by_name_fuzzy(self, name: str) -> list[Contact]:
        """Find contacts with similar names (for deduplication)."""
        stmt = select(Contact).where(Contact.name.ilike(f"%{name}%"))
        return list(self.session.execute(stmt).scalars().all())

    def get_curators(self, min_relevance: Optional[float] = None) -> list[Contact]:
        """Get all curators, optionally filtered by relevance."""
        conditions = [Contact.role.ilike("%curator%")]

        if min_relevance is not None:
            conditions.append(Contact.relevance_score >= min_relevance)

        stmt = (
            select(Contact)
            .where(and_(*conditions))
            .order_by(Contact.relevance_score.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def create(self, contact: Contact) -> Contact:
        """Create a new contact."""
        self.session.add(contact)
        self.session.flush()

        logger.debug(
            "Contact created",
            extra={"extra_data": {"id": contact.id, "name": contact.name}},
        )
        log_create("contact", str(contact.id), {"name": contact.name, "role": contact.role})
        return contact

    def update(self, contact: Contact) -> Contact:
        """Update an existing contact."""
        contact.updated_at = datetime.now()
        self.session.flush()

        logger.debug(
            "Contact updated",
            extra={"extra_data": {"id": contact.id, "name": contact.name}},
        )
        log_update("contact", str(contact.id), {"name": contact.name})
        return contact

    def record_contact(self, contact_id: int, notes: Optional[str] = None) -> Optional[Contact]:
        """Record that we contacted someone."""
        contact = self.get_by_id(contact_id)
        if contact:
            contact.last_contact = datetime.now()
            if notes:
                contact.notes = notes
            contact.status = "contacted"
            return self.update(contact)
        return None

    def delete(self, contact_id: int) -> bool:
        """Delete a contact."""
        contact = self.get_by_id(contact_id)
        if contact:
            self.session.delete(contact)
            logger.debug(
                "Contact deleted",
                extra={"extra_data": {"id": contact_id, "name": contact.name}},
            )
            log_delete("contact", str(contact_id), reason="User deleted")
            return True
        return False

    def count(self, status: Optional[str] = None, role: Optional[str] = None) -> int:
        """Count contacts."""
        from sqlalchemy import func

        stmt = select(func.count(Contact.id))

        conditions = []
        if status:
            conditions.append(Contact.status == status)
        if role:
            conditions.append(Contact.role == role)

        if conditions:
            stmt = stmt.where(and_(*conditions))

        return self.session.execute(stmt).scalar() or 0

    def get_roles(self) -> list[str]:
        """Get all distinct contact roles."""
        from sqlalchemy import distinct

        stmt = select(distinct(Contact.role)).where(Contact.role.isnot(None))
        return [row for row in self.session.execute(stmt).scalars().all()]

    def bulk_create(self, contacts: list[Contact]) -> list[Contact]:
        """Create multiple contacts."""
        self.session.add_all(contacts)
        self.session.flush()
        return contacts
