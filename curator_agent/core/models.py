"""SQLAlchemy ORM models for Curator Agent."""

import json
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class JSONMixin:
    """Mixin for JSON field handling."""

    @staticmethod
    def json_loads(value: Optional[str]) -> Any:
        """Safely load JSON string."""
        if value is None:
            return None
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value

    @staticmethod
    def json_dumps(value: Any) -> Optional[str]:
        """Safely dump to JSON string."""
        if value is None:
            return None
        if isinstance(value, str):
            return value
        return json.dumps(value)


class TimestampMixin:
    """Mixin for timestamp fields."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now(), nullable=False
    )


class Opportunity(Base, JSONMixin, TimestampMixin):
    """Art opportunity model - things you can apply to with a deadline.

    Opportunities are actionable items: residencies, grants, awards, open calls.
    They can be linked to:
    - An Institution (e.g., museum's residency program)
    - An Event (e.g., festival's open call for artists)

    Types: residency, grant, award, fellowship, exhibition (open call), commission
    """

    __tablename__ = "opportunities"

    # Primary key - 8-char hash
    id: Mapped[str] = mapped_column(String(8), primary_key=True)

    # Notion integration
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Basic info
    title: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # residency, grant, etc.

    # Organization
    org_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    org_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    org_location: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    org_country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Content
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    benefits: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array
    tags: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Dates
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    notification_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    event_start: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    event_end: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_rolling: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relevance scoring
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)
    matching_tags: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array
    relevance_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Source tracking
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)  # For dedup index
    discovered_by: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Deduplication
    normalized_title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)  # For dedup index

    # URL verification
    last_checked: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    url_status: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )  # active, broken, moved

    # Status
    status: Mapped[str] = mapped_column(String(20), default="new")  # new, tracked, applied, dismissed

    # Sync tracking
    notion_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Entity relationships (links to Institution/Event)
    institution_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("institutions.id"), nullable=True
    )
    event_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("events.id"), nullable=True
    )

    # Relationships
    applications: Mapped[list["Application"]] = relationship(
        "Application", back_populates="opportunity"
    )
    # Link to parent Institution (e.g., museum offering a residency)
    institution: Mapped[Optional["Institution"]] = relationship(
        "Institution", back_populates="opportunities", foreign_keys=[institution_id]
    )
    # Link to parent Event (e.g., festival with an open call)
    event: Mapped[Optional["Event"]] = relationship(
        "Event", back_populates="opportunities", foreign_keys=[event_id]
    )

    # Indexes
    __table_args__ = (
        Index("idx_opp_deadline", "deadline"),
        Index("idx_opp_status", "status"),
        Index("idx_opp_type", "type"),
        Index("idx_opp_relevance", "relevance_score"),
        Index("idx_opp_normalized_title", "normalized_title"),
        Index("idx_opp_normalized_url", "normalized_url"),
        Index("idx_opp_source_url", "source_url"),
    )

    @property
    def benefits_list(self) -> list:
        """Get benefits as a list."""
        return self.json_loads(self.benefits) or []

    @benefits_list.setter
    def benefits_list(self, value: list) -> None:
        """Set benefits from a list."""
        self.benefits = self.json_dumps(value)

    @property
    def tags_list(self) -> list:
        """Get tags as a list."""
        return self.json_loads(self.tags) or []

    @tags_list.setter
    def tags_list(self, value: list) -> None:
        """Set tags from a list."""
        self.tags = self.json_dumps(value)

    @property
    def matching_tags_list(self) -> list:
        """Get matching tags as a list."""
        return self.json_loads(self.matching_tags) or []

    @matching_tags_list.setter
    def matching_tags_list(self, value: list) -> None:
        """Set matching tags from a list."""
        self.matching_tags = self.json_dumps(value)


class Source(Base, TimestampMixin):
    """Verified source (organization) model."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Basic info
    name: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Verification
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    last_verified: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Cached data
    current_calls: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON

    # Notion integration
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    @property
    def region_list(self) -> list:
        """Get region as a list."""
        data = self.region
        if data is None:
            return []
        try:
            return json.loads(data)
        except (json.JSONDecodeError, TypeError):
            return [data] if data else []

    @region_list.setter
    def region_list(self, value: list) -> None:
        """Set region from a list."""
        self.region = json.dumps(value) if value else None


class Directory(Base, TimestampMixin):
    """Aggregator/directory site model."""

    __tablename__ = "directories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Basic info
    name: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Database, Aggregator, Platform
    check_frequency: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # Weekly, Bi-weekly

    # Verification
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    # Notion integration
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)


class Application(Base, TimestampMixin):
    """Application tracking model."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Linked opportunity
    opportunity_id: Mapped[Optional[str]] = mapped_column(
        String(8), ForeignKey("opportunities.id"), nullable=True
    )
    opportunity: Mapped[Optional["Opportunity"]] = relationship(
        "Opportunity", back_populates="applications"
    )

    # Basic info (stored separately for cases without linked opportunity)
    opportunity_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    organization: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Dates
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    submitted_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    notification_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Status: researching -> preparing -> submitted -> waiting -> accepted|rejected|waitlisted
    status: Mapped[str] = mapped_column(String(20), default="researching")

    # Materials and tracking
    materials: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON checklist
    portal_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmation_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Indexes
    __table_args__ = (
        Index("idx_app_deadline", "deadline"),
        Index("idx_app_status", "status"),
        Index("idx_app_opportunity_id", "opportunity_id"),
    )

    @property
    def materials_dict(self) -> dict:
        """Get materials as a dict."""
        if self.materials is None:
            return {}
        try:
            return json.loads(self.materials)
        except (json.JSONDecodeError, TypeError):
            return {}

    @materials_dict.setter
    def materials_dict(self, value: dict) -> None:
        """Set materials from a dict."""
        self.materials = json.dumps(value) if value else None


class QueryHistory(Base):
    """Query history for deduplication."""

    __tablename__ = "query_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    query_hash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    query_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    used_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())


class ResearchSession(Base):
    """Research session tracking."""

    __tablename__ = "research_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # Counts
    found: Mapped[int] = mapped_column(Integer, default=0)
    verified: Mapped[int] = mapped_column(Integer, default=0)
    added: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SyncLog(Base):
    """Sync log for Notion integration."""

    __tablename__ = "sync_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    direction: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # push, pull
    entity_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    action: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # created, updated, skipped, error
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON-encoded details
    synced_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())


class Setting(Base):
    """Application settings storage."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())


class Institution(Base, JSONMixin, TimestampMixin):
    """Art institution model (museums, galleries, art centers).

    Institutions are permanent organizations in the directory.
    They can host Events and have Opportunities (open calls, residencies, etc.)
    linked to them.

    Example: MoMA (Institution) → hosts exhibitions → has open calls (Opportunities)
    """

    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Basic info
    name: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # museum, gallery, art_center, cultural_center

    # Location
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Contact
    website: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Profile
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    focus_areas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array
    year_founded: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Relevance
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)
    relevance_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Status
    status: Mapped[str] = mapped_column(String(20), default="new")  # new, tracked, contacted, archived

    # Verification
    last_verified: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relationships
    events: Mapped[list["Event"]] = relationship("Event", back_populates="institution")
    contacts: Mapped[list["Contact"]] = relationship("Contact", back_populates="institution")
    opportunities: Mapped[list["Opportunity"]] = relationship(
        "Opportunity", back_populates="institution", foreign_keys="Opportunity.institution_id"
    )

    # Indexes
    __table_args__ = (
        Index("idx_inst_type", "type"),
        Index("idx_inst_country", "country"),
        Index("idx_inst_relevance", "relevance_score"),
    )

    @property
    def focus_areas_list(self) -> list:
        """Get focus areas as a list."""
        return self.json_loads(self.focus_areas) or []

    @focus_areas_list.setter
    def focus_areas_list(self, value: list) -> None:
        """Set focus areas from a list."""
        self.focus_areas = self.json_dumps(value)


class Event(Base, JSONMixin, TimestampMixin):
    """Art event model (festivals, biennales, conferences, fairs).

    Events are recurring/periodic happenings in the directory (like Institutions).
    When an Event has an open call, a separate Opportunity is created and
    linked to this Event via event_id.

    Example: Ars Electronica (Event) → announces open call → creates Opportunity
             with event_id pointing to Ars Electronica

    The has_open_call flag indicates if there's currently an active call.
    The actual call details (deadline, requirements) go in the linked Opportunity.
    """

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Basic info
    name: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # festival, biennale, conference, fair, exhibition

    # Host institution (optional)
    institution_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("institutions.id"), nullable=True
    )
    institution: Mapped[Optional["Institution"]] = relationship(
        "Institution", back_populates="events"
    )

    # Location (if different from institution)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    venue: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Dates
    start_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Recurrence (for annual events)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    recurrence_pattern: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # annual, biennial, etc.
    edition: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # "2026", "15th edition"

    # Content
    website: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    theme: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    focus_areas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array

    # Open call flag (actual call details are in linked Opportunity)
    has_open_call: Mapped[bool] = mapped_column(Boolean, default=False)
    open_call_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # Quick reference

    # Relevance
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)

    # Opportunities linked to this event (open calls, exhibitions, etc.)
    opportunities: Mapped[list["Opportunity"]] = relationship(
        "Opportunity", back_populates="event", foreign_keys="Opportunity.event_id"
    )

    # Status
    status: Mapped[str] = mapped_column(String(20), default="new")  # new, tracked, attending, attended, archived

    # Indexes
    __table_args__ = (
        Index("idx_event_type", "type"),
        Index("idx_event_start", "start_date"),
        Index("idx_event_country", "country"),
    )

    @property
    def focus_areas_list(self) -> list:
        """Get focus areas as a list."""
        return self.json_loads(self.focus_areas) or []

    @focus_areas_list.setter
    def focus_areas_list(self, value: list) -> None:
        """Set focus areas from a list."""
        self.focus_areas = self.json_dumps(value)


class Contact(Base, JSONMixin, TimestampMixin):
    """Contact/person model (curators, gallerists, directors)."""

    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Basic info
    name: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)  # curator, director, gallerist, critic

    # Affiliation
    institution_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("institutions.id"), nullable=True
    )
    institution: Mapped[Optional["Institution"]] = relationship(
        "Institution", back_populates="contacts"
    )
    organization_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # If no linked institution

    # Contact info
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Social/professional links
    linkedin: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    instagram: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    twitter: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Profile
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    focus_areas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array
    location: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Relevance
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)
    relevance_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Interaction tracking
    status: Mapped[str] = mapped_column(String(20), default="new")  # new, researched, contacted, met, ongoing
    last_contact: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Indexes
    __table_args__ = (
        Index("idx_contact_role", "role"),
        Index("idx_contact_relevance", "relevance_score"),
    )

    @property
    def focus_areas_list(self) -> list:
        """Get focus areas as a list."""
        return self.json_loads(self.focus_areas) or []

    @focus_areas_list.setter
    def focus_areas_list(self, value: list) -> None:
        """Set focus areas from a list."""
        self.focus_areas = self.json_dumps(value)


class Partnership(Base, JSONMixin, TimestampMixin):
    """Partnership/collaboration model (tech partnerships, brand collaborations)."""

    __tablename__ = "partnerships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notion_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    # Basic info
    name: Mapped[str] = mapped_column(Text, nullable=False)
    organization: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # tech_residency, brand_collab, research_lab, innovation_program

    # Contact
    website: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_person: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Program details
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    benefits: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array
    requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Application info
    has_application: Mapped[bool] = mapped_column(Boolean, default=False)
    application_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_rolling: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relevance
    relevance_score: Mapped[float] = mapped_column(Float, default=0.5)

    # Status
    status: Mapped[str] = mapped_column(String(20), default="new")  # new, researched, applied, active, completed

    # Indexes
    __table_args__ = (
        Index("idx_partner_type", "type"),
        Index("idx_partner_deadline", "deadline"),
    )

    @property
    def benefits_list(self) -> list:
        """Get benefits as a list."""
        return self.json_loads(self.benefits) or []

    @benefits_list.setter
    def benefits_list(self, value: list) -> None:
        """Set benefits from a list."""
        self.benefits = self.json_dumps(value)
