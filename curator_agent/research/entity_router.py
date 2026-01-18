"""Routes research results to appropriate entity types.

When research discovers items, this module:
1. Determines the correct entity type from the category
2. Converts raw data to the appropriate model
3. Routes to the correct repository for saving

Entity Types:
- Opportunity: Things you can apply to (residencies, grants, awards)
- Institution: Permanent organizations (museums, galleries, art centers)
- Event: Recurring happenings (festivals, biennales, conferences)
- Contact: People (curators, directors, gallerists)
- Partnership: Corporate collaborations (tech residencies, brand partnerships)
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional, Union

from sqlalchemy.orm import Session

from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import (
    Contact,
    Event,
    Institution,
    Opportunity,
    Partnership,
)
from curator_agent.core.repositories.contacts import ContactRepository
from curator_agent.core.repositories.events import EventRepository
from curator_agent.core.repositories.institutions import InstitutionRepository
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.partnerships import PartnershipRepository
from curator_agent.utils.date_parser import parse_deadline
from curator_agent.utils.hashing import generate_id, normalize_text

logger = get_logger("research.entity_router")


class EntityType(Enum):
    """Types of entities in the system."""

    OPPORTUNITY = "opportunity"
    INSTITUTION = "institution"
    EVENT = "event"
    CONTACT = "contact"
    PARTNERSHIP = "partnership"


# Category to entity type mapping
CATEGORY_ENTITY_MAP = {
    # Opportunities (things to apply to with deadlines)
    "residencies": EntityType.OPPORTUNITY,
    "grants": EntityType.OPPORTUNITY,
    "awards": EntityType.OPPORTUNITY,
    "exhibitions": EntityType.OPPORTUNITY,
    "fellowships": EntityType.OPPORTUNITY,

    # Institutions (permanent organizations - directory entries)
    "museums": EntityType.INSTITUTION,
    "art-centers": EntityType.INSTITUTION,
    "galleries": EntityType.INSTITUTION,
    "immersive-venues": EntityType.INSTITUTION,

    # Events (recurring happenings - directory entries)
    # Note: When events have open calls, those become Opportunities
    "festivals": EntityType.EVENT,
    "biennales": EntityType.EVENT,
    "conferences": EntityType.EVENT,
    "fairs": EntityType.EVENT,

    # Contacts (people)
    "curators": EntityType.CONTACT,

    # Partnerships
    "tech-partnerships": EntityType.PARTNERSHIP,
}


def get_entity_type(category: str) -> EntityType:
    """Get entity type for a research category.

    Args:
        category: Research category name

    Returns:
        EntityType enum value
    """
    return CATEGORY_ENTITY_MAP.get(category, EntityType.OPPORTUNITY)


@dataclass
class RoutingResult:
    """Result of routing an item to an entity."""

    entity_type: EntityType
    entity: Union[Opportunity, Institution, Event, Contact, Partnership]
    entity_id: Union[str, int]
    created: bool = True


class EntityRouter:
    """Routes research results to appropriate entity repositories."""

    def __init__(self, session: Session):
        self.session = session
        self._repos = {
            EntityType.OPPORTUNITY: OpportunityRepository(session),
            EntityType.INSTITUTION: InstitutionRepository(session),
            EntityType.EVENT: EventRepository(session),
            EntityType.CONTACT: ContactRepository(session),
            EntityType.PARTNERSHIP: PartnershipRepository(session),
        }

    def get_repository(self, entity_type: EntityType):
        """Get repository for an entity type."""
        return self._repos[entity_type]

    def route_and_save(
        self,
        data: dict[str, Any],
        category: str,
        discovered_by: str = "research_engine",
    ) -> RoutingResult:
        """Convert and save research data to appropriate entity.

        Args:
            data: Raw research data
            category: Research category
            discovered_by: Source of discovery

        Returns:
            RoutingResult with entity type and saved entity
        """
        entity_type = get_entity_type(category)
        converter = self._get_converter(entity_type)

        # Convert to entity
        entity = converter(data, category, discovered_by)

        # Save via repository
        repo = self._repos[entity_type]
        saved = repo.create(entity)

        logger.debug(
            "Routed entity",
            extra={
                "extra_data": {
                    "category": category,
                    "entity_type": entity_type.value,
                    "title": data.get("title", ""),
                }
            },
        )

        # Get entity ID (string for Opportunity, int for others)
        entity_id = saved.id

        return RoutingResult(
            entity_type=entity_type,
            entity=saved,
            entity_id=entity_id,
        )

    def _get_converter(self, entity_type: EntityType):
        """Get converter function for entity type."""
        converters = {
            EntityType.OPPORTUNITY: convert_to_opportunity,
            EntityType.INSTITUTION: convert_to_institution,
            EntityType.EVENT: convert_to_event,
            EntityType.CONTACT: convert_to_contact,
            EntityType.PARTNERSHIP: convert_to_partnership,
        }
        return converters[entity_type]


# =============================================================================
# Entity Converters
# =============================================================================


def convert_to_opportunity(
    data: dict[str, Any],
    category: str,
    discovered_by: str,
) -> Opportunity:
    """Convert research data to Opportunity."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # Handle organization - could be string or dict
    org_name = data.get("organization", "")
    if isinstance(org_name, dict):
        org_name = org_name.get("name", "")

    location = data.get("location", "")
    url = data.get("url", "")
    title = data.get("title", "")

    # Extract country from location
    country = _extract_country(location)

    # Parse deadline
    deadline_str = data.get("deadline", "")
    deadline = None
    if deadline_str:
        parsed = parse_deadline(deadline_str)
        if parsed:
            deadline = datetime.combine(parsed, datetime.min.time())

    is_rolling = "rolling" in str(deadline_str).lower() if deadline_str else False

    # Convert relevance to score
    relevance_str = data.get("relevance", "medium")
    relevance_mapping = {"high": 0.85, "medium": 0.55, "low": 0.25}
    relevance_score = relevance_mapping.get(str(relevance_str).lower(), 0.5)

    # Generate ID
    opp_id = generate_id(title, org_name, url)

    # Normalize type (residencies -> residency, exhibitions -> exhibition)
    type_map = {
        "residencies": "residency",
        "grants": "grant",
        "awards": "award",
        "exhibitions": "exhibition",
        "fellowships": "fellowship",
    }
    opp_type = type_map.get(category, category.rstrip("s") if category else "opportunity")

    # Handle benefits
    benefits = data.get("benefits", [])
    if isinstance(benefits, list):
        benefits_json = Opportunity.json_dumps(benefits)
    else:
        benefits_json = None

    return Opportunity(
        id=opp_id,
        title=title,
        type=opp_type,
        org_name=org_name,
        org_url=None,
        org_location=location,
        org_country=country,
        description=data.get("description") or data.get("relevance_reason", ""),
        benefits=benefits_json,
        tags=None,
        deadline=deadline,
        is_rolling=is_rolling,
        relevance_score=relevance_score,
        relevance_notes=data.get("relevance_reason", ""),
        source_url=url,
        discovered_by=discovered_by,
        last_checked=now,
        url_status="active",
        status="new",
        created_at=now,
        updated_at=now,
    )


def convert_to_institution(
    data: dict[str, Any],
    category: str,
    discovered_by: str,
) -> Institution:
    """Convert research data to Institution."""
    # Map category to institution type
    type_map = {
        "museums": "museum",
        "art-centers": "art_center",
        "galleries": "gallery",
        "immersive-venues": "immersive_venue",
    }

    location = data.get("location", "")
    name = data.get("title") or data.get("name", "")

    # Convert relevance to score
    relevance_str = data.get("relevance", "medium")
    relevance_mapping = {"high": 0.85, "medium": 0.55, "low": 0.25}
    relevance_score = relevance_mapping.get(str(relevance_str).lower(), 0.5)

    return Institution(
        name=name,
        type=type_map.get(category, "other"),
        city=_extract_city(location),
        country=_extract_country(location),
        website=data.get("url"),
        description=data.get("description") or data.get("relevance_reason", ""),
        relevance_score=relevance_score,
        relevance_notes=data.get("relevance_reason", ""),
        status="new",
    )


def convert_to_event(
    data: dict[str, Any],
    category: str,
    discovered_by: str,
) -> Event:
    """Convert research data to Event."""
    type_map = {
        "festivals": "festival",
        "biennales": "biennale",
        "conferences": "conference",
        "fairs": "fair",
    }

    location = data.get("location", "")
    name = data.get("title") or data.get("name", "")

    # Try to parse dates
    start_date = None
    end_date = None
    dates_str = data.get("dates") or data.get("date", "")
    if dates_str:
        parsed = _parse_date_range(dates_str)
        if parsed:
            start_date, end_date = parsed

    # Convert relevance to score
    relevance_str = data.get("relevance", "medium")
    relevance_mapping = {"high": 0.85, "medium": 0.55, "low": 0.25}
    relevance_score = relevance_mapping.get(str(relevance_str).lower(), 0.5)

    # Detect if event is recurring
    is_recurring = _detect_recurring(data)

    # Check if there's an open call mentioned
    has_open_call = _detect_open_call(data)
    open_call_deadline = None
    if has_open_call and data.get("deadline"):
        parsed = parse_deadline(data["deadline"])
        if parsed:
            open_call_deadline = datetime.combine(parsed, datetime.min.time())

    return Event(
        name=name,
        type=type_map.get(category, "event"),
        city=_extract_city(location),
        country=_extract_country(location),
        website=data.get("url"),
        description=data.get("description") or data.get("relevance_reason", ""),
        start_date=start_date,
        end_date=end_date,
        is_recurring=is_recurring,
        has_open_call=has_open_call,
        open_call_deadline=open_call_deadline,
        relevance_score=relevance_score,
        status="new",
    )


def convert_to_contact(
    data: dict[str, Any],
    category: str,
    discovered_by: str,
) -> Contact:
    """Convert research data to Contact."""
    name = data.get("title") or data.get("name", "")

    # Handle organization - could be string or dict
    org_name = data.get("organization", "")
    if isinstance(org_name, dict):
        org_name = org_name.get("name", "")

    # Convert relevance to score
    relevance_str = data.get("relevance", "medium")
    relevance_mapping = {"high": 0.85, "medium": 0.55, "low": 0.25}
    relevance_score = relevance_mapping.get(str(relevance_str).lower(), 0.5)

    return Contact(
        name=name,
        role="curator",  # Default for curators category
        organization_name=org_name,
        website=data.get("url"),
        bio=data.get("description") or data.get("relevance_reason", ""),
        location=data.get("location"),
        relevance_score=relevance_score,
        relevance_notes=data.get("relevance_reason", ""),
        status="new",
    )


def convert_to_partnership(
    data: dict[str, Any],
    category: str,
    discovered_by: str,
) -> Partnership:
    """Convert research data to Partnership."""
    title = data.get("title", "")

    # Handle organization - could be string or dict
    org_name = data.get("organization", "")
    if isinstance(org_name, dict):
        org_name = org_name.get("name", "")

    # Parse deadline
    deadline = None
    deadline_str = data.get("deadline", "")
    if deadline_str:
        parsed = parse_deadline(deadline_str)
        if parsed:
            deadline = datetime.combine(parsed, datetime.min.time())

    is_rolling = "rolling" in str(deadline_str).lower() if deadline_str else False

    # Convert relevance to score
    relevance_str = data.get("relevance", "medium")
    relevance_mapping = {"high": 0.85, "medium": 0.55, "low": 0.25}
    relevance_score = relevance_mapping.get(str(relevance_str).lower(), 0.5)

    return Partnership(
        name=title,
        organization=org_name or "Unknown",
        type="tech_residency",  # Default for tech-partnerships
        website=data.get("url"),
        description=data.get("description") or data.get("relevance_reason", ""),
        deadline=deadline,
        has_application=bool(deadline),
        is_rolling=is_rolling,
        relevance_score=relevance_score,
        status="new",
    )


# =============================================================================
# Helper Functions
# =============================================================================


def _extract_city(location: str) -> Optional[str]:
    """Extract city from location string like 'Berlin, Germany'."""
    if not location:
        return None
    parts = [p.strip() for p in location.split(",")]
    return parts[0] if parts else None


def _extract_country(location: str) -> Optional[str]:
    """Extract country from location string like 'Berlin, Germany'."""
    if not location:
        return None
    parts = [p.strip() for p in location.split(",")]
    return parts[-1] if len(parts) > 1 else parts[0] if parts else None


def _parse_date_range(date_str: str) -> Optional[tuple[datetime, datetime]]:
    """Parse date range like 'March 15-20, 2026' or 'Sep 2026'.

    Returns tuple of (start_date, end_date) or None if parsing fails.
    """
    if not date_str:
        return None

    # Try to parse as single date first
    parsed = parse_deadline(date_str)
    if parsed:
        start = datetime.combine(parsed, datetime.min.time())
        return (start, start)

    # TODO: Add more sophisticated date range parsing
    return None


def _detect_recurring(data: dict) -> bool:
    """Detect if event is recurring (annual, biennial, etc.)."""
    text = f"{data.get('title', '')} {data.get('description', '')}".lower()
    recurring_keywords = [
        "annual",
        "yearly",
        "biennial",
        "biannual",
        "triennial",
        "edition",
        "th edition",
        "nd edition",
        "st edition",
    ]
    return any(keyword in text for keyword in recurring_keywords)


def _detect_open_call(data: dict) -> bool:
    """Detect if event has an open call."""
    text = f"{data.get('title', '')} {data.get('description', '')}".lower()
    open_call_keywords = [
        "open call",
        "call for",
        "submission",
        "apply",
        "application",
        "deadline",
    ]
    return any(keyword in text for keyword in open_call_keywords)
