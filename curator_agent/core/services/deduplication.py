"""Deduplication service for opportunities.

Implements 3-layer duplicate detection:
1. URL match (strongest signal)
2. Title + Organization match
3. Hash ID match
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Opportunity
from curator_agent.utils.hashing import generate_id, normalize_text
from curator_agent.utils.url_normalizer import normalize_url
from curator_agent.utils.date_parser import parse_deadline

logger = get_logger("core.services.deduplication")


@dataclass
class DuplicateResult:
    """Result of duplicate check."""

    is_duplicate: bool
    reason: Optional[str] = None
    existing_id: Optional[str] = None
    match_type: Optional[str] = None  # "url", "title_org", "id"


@dataclass
class MergeStats:
    """Statistics from a merge operation."""

    processed: int = 0
    added: int = 0
    duplicates: int = 0
    errors: int = 0
    new_entries: list = None
    duplicate_entries: list = None

    def __post_init__(self):
        if self.new_entries is None:
            self.new_entries = []
        if self.duplicate_entries is None:
            self.duplicate_entries = []


class DeduplicationService:
    """Service for detecting and handling duplicate opportunities."""

    def __init__(self, session: Session):
        self.session = session
        self._url_index: set[str] = set()
        self._title_org_index: set[str] = set()
        self._id_index: set[str] = set()
        self._index_built = False

    def build_index(self) -> None:
        """Build indexes from existing opportunities in database."""
        from sqlalchemy import select

        logger.info("Building deduplication index")
        stmt = select(Opportunity)
        opportunities = list(self.session.execute(stmt).scalars().all())

        self._url_index.clear()
        self._title_org_index.clear()
        self._id_index.clear()

        for opp in opportunities:
            # URL index
            if opp.source_url:
                self._url_index.add(normalize_url(opp.source_url))

            # Title + Org index
            title = normalize_text(opp.title)
            org = normalize_text(opp.org_name) if opp.org_name else ""
            if title and org:
                self._title_org_index.add(f"{title}|{org}")

            # ID index
            self._id_index.add(opp.id)

        self._index_built = True
        logger.info(
            "Deduplication index built",
            extra={
                "extra_data": {
                    "total_opportunities": len(opportunities),
                    "url_index_size": len(self._url_index),
                    "title_org_index_size": len(self._title_org_index),
                }
            },
        )

    def _ensure_index(self) -> None:
        """Ensure indexes are built."""
        if not self._index_built:
            self.build_index()

    def check_duplicate(
        self,
        title: str,
        org_name: Optional[str] = None,
        source_url: Optional[str] = None,
        opp_id: Optional[str] = None,
    ) -> DuplicateResult:
        """Check if an opportunity is a duplicate.

        Checks in order:
        1. URL match (if source_url provided)
        2. Title + Organization match
        3. ID match (if opp_id provided)

        Returns:
            DuplicateResult with is_duplicate flag and details
        """
        self._ensure_index()

        # Check URL first (strongest signal)
        if source_url:
            normalized_url = normalize_url(source_url)
            if normalized_url and normalized_url in self._url_index:
                return DuplicateResult(
                    is_duplicate=True,
                    reason=f"URL match: {source_url}",
                    match_type="url",
                )

        # Check title + org
        normalized_title = normalize_text(title)
        normalized_org = normalize_text(org_name) if org_name else ""

        if normalized_title and normalized_org:
            key = f"{normalized_title}|{normalized_org}"
            if key in self._title_org_index:
                return DuplicateResult(
                    is_duplicate=True,
                    reason=f"Title+Org match: {title} / {org_name}",
                    match_type="title_org",
                )

        # Check ID
        if opp_id and opp_id in self._id_index:
            logger.debug(
                "Duplicate found by ID",
                extra={"extra_data": {"title": title, "opp_id": opp_id}},
            )
            return DuplicateResult(
                is_duplicate=True,
                reason=f"ID match: {opp_id}",
                existing_id=opp_id,
                match_type="id",
            )

        logger.debug("No duplicate found", extra={"extra_data": {"title": title}})
        return DuplicateResult(is_duplicate=False)

    def add_to_index(self, opportunity: Opportunity) -> None:
        """Add an opportunity to the indexes."""
        if opportunity.source_url:
            self._url_index.add(normalize_url(opportunity.source_url))

        title = normalize_text(opportunity.title)
        org = normalize_text(opportunity.org_name) if opportunity.org_name else ""
        if title and org:
            self._title_org_index.add(f"{title}|{org}")

        self._id_index.add(opportunity.id)

    def remove_from_index(self, opportunity: Opportunity) -> None:
        """Remove an opportunity from the indexes."""
        if opportunity.source_url:
            self._url_index.discard(normalize_url(opportunity.source_url))

        title = normalize_text(opportunity.title)
        org = normalize_text(opportunity.org_name) if opportunity.org_name else ""
        if title and org:
            self._title_org_index.discard(f"{title}|{org}")

        self._id_index.discard(opportunity.id)


def convert_research_to_opportunity(
    data: dict,
    category: str,
    discovered_by: str = "research",
) -> Opportunity:
    """Convert research format data to Opportunity model.

    Args:
        data: Raw opportunity data from research
        category: Opportunity category (residencies, grants, etc.)
        discovered_by: Source of discovery

    Returns:
        Opportunity model instance (not yet committed)
    """
    now = datetime.now(timezone.utc)

    # Handle organization - could be string or dict
    org_name = data.get("organization", "")
    if isinstance(org_name, dict):
        org_name = org_name.get("name", "")

    location = data.get("location", "")
    url = data.get("url", "")
    title = data.get("title", "")

    # Extract country from location
    country = ""
    if location:
        parts = [p.strip() for p in location.split(",")]
        if parts:
            country = parts[-1]

    # Parse deadline
    deadline_str = data.get("deadline", "")
    deadline = parse_deadline(deadline_str) if deadline_str else None
    is_rolling = "rolling" in str(deadline_str).lower() if deadline_str else False

    # Convert relevance to score
    relevance_str = data.get("relevance", "medium")
    relevance_mapping = {"high": 0.85, "medium": 0.55, "low": 0.25}
    relevance_score = relevance_mapping.get(relevance_str.lower(), 0.5)

    # Generate ID
    opp_id = generate_id(title, org_name, url)

    # Normalize type (residencies -> residency)
    opp_type = category.rstrip("s") if category else "opportunity"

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
        description=data.get("relevance_reason", ""),
        benefits=benefits_json,
        tags=None,
        deadline=datetime.combine(deadline, datetime.min.time()) if deadline else None,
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


def extract_country(location: str) -> str:
    """Extract country from location string."""
    if not location:
        return "Unknown"

    # Common patterns: "City, Country" or "City, State, Country"
    parts = [p.strip() for p in location.split(",")]
    if parts:
        return parts[-1]
    return location
