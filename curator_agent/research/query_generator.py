"""Dynamic search query generator.

Generates varied search queries by randomly combining:
- Keywords (from artist profile)
- Locations (cities, regions, countries)
- Timing (months, seasons, years)
- Event types (residency, grant, festival, etc.)
- Platforms (for site: operator searches)
"""

import random
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

from sqlalchemy.orm import Session

from curator_agent.config import get_config
from curator_agent.core.database import session_scope
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import QueryHistory
from curator_agent.utils.hashing import get_hash

logger = get_logger("research.query_generator")


# Map research categories to entity types
# This determines which database table/model is used for each category
#
# IMPORTANT: Events and Institutions are DIRECTORY entries (like a catalog).
# When they have open calls, those become separate Opportunity entries linked
# to the parent Event/Institution.
#
# Example flow for festivals:
#   1. Research finds "Ars Electronica" → creates Event entry
#   2. If it has an open call → creates Opportunity with event_id = Ars Electronica
#   3. Opportunity shows in deadlines, Event stays in directory
#
CATEGORY_ENTITY_MAP = {
    # Opportunities (things you can APPLY to with a deadline)
    "residencies": "opportunity",
    "grants": "opportunity",
    "awards": "opportunity",
    "exhibitions": "opportunity",  # Open calls for exhibitions
    "fellowships": "opportunity",  # Museum, research, foundation fellowships

    # Institutions (permanent organizations - DIRECTORY entries)
    # When they offer opportunities, create linked Opportunity records
    "museums": "institution",
    "art-centers": "institution",
    "galleries": "institution",
    "immersive-venues": "institution",  # Immersive experience venues

    # Events (recurring happenings - DIRECTORY entries)
    # When they have open calls, create linked Opportunity records
    "festivals": "event",
    "biennales": "event",
    "conferences": "event",
    "fairs": "event",

    # Contacts (people)
    "curators": "contact",

    # Partnerships
    "tech-partnerships": "partnership",
}


def get_entity_type(category: str) -> str:
    """Get the entity type for a research category.

    Args:
        category: Research category name (e.g., 'residencies', 'museums')

    Returns:
        Entity type: 'opportunity', 'institution', 'event', 'contact', or 'partnership'
    """
    return CATEGORY_ENTITY_MAP.get(category, "opportunity")


def get_categories_for_entity(entity_type: str) -> list[str]:
    """Get all research categories that map to a given entity type.

    Args:
        entity_type: The entity type (e.g., 'institution', 'event')

    Returns:
        List of category names that use this entity type
    """
    return [cat for cat, ent in CATEGORY_ENTITY_MAP.items() if ent == entity_type]


# Category-specific weights (which keyword groups to prioritize)
CATEGORY_WEIGHTS = {
    "residencies": {
        "keywords": ["primary", "technical", "crossover"],
        "types": ["primary"],
        "locations": ["europe_major", "north_america", "gulf", "asia"],
        "explicit_types": [
            "residency",
            "artist residency",
            "artist-in-residence",
            "studio program",
            "artist program",
        ],
    },
    "grants": {
        "keywords": ["primary", "crossover", "traditional"],
        "types": ["primary"],
        "locations": ["regions", "gulf_countries"],
        "explicit_types": ["grant", "funding", "fellowship", "award", "prize"],
    },
    "festivals": {
        "keywords": ["primary", "technical", "audiovisual"],
        "types": ["events"],
        "locations": ["europe_major", "europe_secondary", "asia"],
        "explicit_types": ["festival", "art festival", "media festival", "digital festival"],
    },
    "exhibitions": {
        "keywords": ["primary", "installation", "traditional"],
        "types": ["primary", "institutional"],
        "locations": ["europe_major", "gulf", "north_america"],
        "explicit_types": [
            "exhibition",
            "solo exhibition",
            "group exhibition",
            "open call",
            "gallery exhibition",
        ],
    },
    "biennales": {
        "keywords": ["primary", "crossover", "traditional"],
        "types": ["events"],
        "locations": ["europe_major", "gulf", "mena", "asia", "latin_america"],
        "explicit_types": ["biennale", "biennial", "triennale"],
    },
    "awards": {
        "keywords": ["primary", "technical", "emerging"],
        "types": ["primary"],
        "locations": ["regions"],
        "explicit_types": ["award", "prize", "competition", "art prize"],
    },
    "fellowships": {
        "keywords": ["primary", "technical", "crossover"],
        "types": ["primary", "academic"],
        "locations": ["north_america", "europe_major"],
        "explicit_types": [
            "fellowship",
            "artist fellowship",
            "museum fellowship",
            "research fellowship",
            "technology fellowship",
        ],
    },
    "conferences": {
        "keywords": ["technical", "crossover", "emerging"],
        "types": ["events", "academic"],
        "locations": ["europe_major", "north_america", "asia"],
        "explicit_types": [
            "conference",
            "symposium",
            "summit",
            "workshop",
            "artist talk",
        ],
    },
    "fairs": {
        "keywords": ["primary", "traditional"],
        "types": ["events"],
        "locations": ["europe_major", "gulf", "north_america", "asia"],
        "explicit_types": ["art fair", "fair"],
    },
    "galleries": {
        "keywords": ["primary", "installation", "traditional"],
        "types": ["institutional"],
        "locations": ["europe_major", "north_america", "gulf"],
        "explicit_types": [
            "gallery",
            "gallery exhibition",
            "gallery representation",
            "open call",
        ],
    },
    "curators": {
        "keywords": ["primary", "crossover"],
        "types": ["institutional", "academic"],
        "locations": ["europe_major", "north_america"],
        "explicit_types": ["curator", "curatorial", "curating"],
    },
    "tech-partnerships": {
        "keywords": ["primary", "technical", "emerging"],
        "types": ["tech", "programs"],
        "locations": ["north_america", "europe_major"],
        "explicit_types": [
            "tech residency",
            "artist collaboration",
            "creative technologist",
            "innovation lab",
            "brand partnership",
        ],
    },
    "museums": {
        "keywords": ["primary", "installation", "traditional"],
        "types": ["institutional"],
        "locations": ["europe_major", "gulf", "north_america", "asia"],
        "explicit_types": ["museum", "museum exhibition", "museum commission"],
    },
    "art-centers": {
        "keywords": ["primary", "technical", "crossover"],
        "types": ["institutional", "programs"],
        "locations": ["europe_major", "europe_secondary"],
        "explicit_types": [
            "art center",
            "arts center",
            "cultural center",
            "media center",
        ],
    },
    "immersive-venues": {
        "keywords": ["primary", "technical", "audiovisual", "installation"],
        "types": ["institutional", "events"],
        "locations": ["north_america", "europe_major", "asia", "gulf"],
        "explicit_types": [
            "immersive experience",
            "immersive art",
            "immersive museum",
            "immersive gallery",
            "digital art space",
            "experiential art",
            "projection mapping venue",
            "immersive exhibition",
        ],
    },
}

# Query patterns
PATTERNS = [
    "basic",
    "location",
    "site",
    "full",
    "action",
    "location_action",
    "quoted",
    "region",
]

# Region to location group mapping
REGION_GROUPS = {
    "europe": ["europe_major", "europe_secondary"],
    "north_america": ["north_america"],
    "asia": ["asia"],
    "gulf": ["gulf", "gulf_countries"],
    "mena": ["mena"],
    "latin_america": ["latin_america"],
    "oceania": ["oceania"],
    "africa": ["africa"],
}

# Month name variations for filtering
MONTH_NAMES = {
    "january": ["January 2026", "Jan 2026"],
    "february": ["February 2026", "Feb 2026"],
    "march": ["March 2026", "Mar 2026"],
    "april": ["April 2026", "Apr 2026"],
    "may": ["May 2026"],
    "june": ["June 2026", "Jun 2026"],
    "july": ["July 2026", "Jul 2026"],
    "august": ["August 2026", "Aug 2026"],
    "september": ["September 2026", "Sep 2026"],
    "october": ["October 2026", "Oct 2026"],
    "november": ["November 2026", "Nov 2026"],
    "december": ["December 2026", "Dec 2026"],
}


class QueryGenerator:
    """Generates varied search queries for opportunity research."""

    def __init__(self, blocks_file: Optional[Path] = None):
        """Initialize with optional custom blocks file."""
        self.blocks_file = blocks_file
        self._blocks: Optional[dict] = None
        # Track used elements to ensure variety (rotation)
        self._used_keywords: set[str] = set()
        self._used_locations: set[str] = set()
        self._used_timing: set[str] = set()

    def reset_rotation(self) -> None:
        """Reset rotation tracking for fresh variety."""
        self._used_keywords.clear()
        self._used_locations.clear()
        self._used_timing.clear()
        logger.debug("Reset keyword/location/timing rotation")

    @property
    def blocks(self) -> dict:
        """Load query building blocks lazily."""
        if self._blocks is None:
            self._blocks = self._load_blocks()
        return self._blocks

    def _load_blocks(self) -> dict:
        """Load query building blocks from YAML file."""
        if self.blocks_file and self.blocks_file.exists():
            blocks_path = self.blocks_file
        else:
            # Try legacy location
            config = get_config()
            legacy_path = config.legacy_data_dir
            if legacy_path:
                blocks_path = legacy_path / "query_blocks.yaml"
            else:
                # Default fallback
                blocks_path = Path(__file__).parent.parent.parent / "data" / "query_blocks.yaml"

        if not blocks_path.exists():
            return self._get_default_blocks()

        with open(blocks_path, "r") as f:
            content = f.read()
            # Split by --- and parse each document
            docs = list(yaml.safe_load_all(content))
            # Merge all documents into one dict
            blocks = {}
            for doc in docs:
                if doc:
                    blocks.update(doc)
            return blocks

    def _get_default_blocks(self) -> dict:
        """Return minimal default blocks if no file found."""
        return {
            "keywords": {
                "primary": [
                    "AI art",
                    "digital art",
                    "new media art",
                    "generative art",
                    "computational art",
                ],
                "technical": ["interactive installation", "data visualization", "machine learning art"],
            },
            "locations": {
                "europe_major": ["Berlin", "London", "Amsterdam", "Paris", "Vienna"],
                "north_america": ["New York", "Los Angeles", "San Francisco"],
                "gulf": ["Dubai", "Abu Dhabi", "Doha", "Sharjah"],
            },
            "timing": {
                "years": ["2025", "2026"],
                "months": ["January", "February", "March", "April", "May", "June"],
            },
            "event_types": {
                "actions": ["open call", "deadline", "application", "submission"],
            },
            "platforms": {
                "general": ["e-flux.com", "transartists.org", "resartis.org"],
            },
        }

    def _pick_random(
        self, block_type: str, category: str, count: int = 1
    ) -> list[str]:
        """Pick random items from a block type, weighted by category preferences."""
        weights = CATEGORY_WEIGHTS.get(category, {})
        preferred_groups = weights.get(block_type, [])

        # Collect all items from preferred groups
        items = []
        block_data = self.blocks.get(block_type, {})

        if isinstance(block_data, dict):
            for group_name, group_items in block_data.items():
                if isinstance(group_items, list):
                    # Weight preferred groups higher
                    weight = 3 if group_name in preferred_groups else 1
                    items.extend(group_items * weight)
        elif isinstance(block_data, list):
            items = block_data

        if not items:
            return []

        # Pick random unique items
        random.shuffle(items)
        return list(set(items[: count * 3]))[:count]

    def _pick_keyword(self, category: str) -> str:
        """Pick a random keyword with rotation to avoid repetition."""
        keywords = self.blocks.get("keywords", {})
        weights = CATEGORY_WEIGHTS.get(category, {}).get("keywords", [])

        all_keywords = []
        for group_name, items in keywords.items():
            if isinstance(items, list):
                weight = 3 if group_name in weights else 1
                all_keywords.extend(items * weight)

        if not all_keywords:
            return "digital art"

        # Filter out already-used keywords
        available = [k for k in all_keywords if k not in self._used_keywords]

        # If all used, reset rotation and use full pool
        if not available:
            self._used_keywords.clear()
            available = all_keywords

        chosen = random.choice(available)
        self._used_keywords.add(chosen)
        return chosen

    def _pick_location(self, category: str, region_filter: str = "all") -> str:
        """Pick a random location with rotation to avoid repetition.

        Args:
            category: Category for weight preferences
            region_filter: Filter to specific region ("all" for any region)
        """
        locations = self.blocks.get("locations", {})
        weights = CATEGORY_WEIGHTS.get(category, {}).get("locations", [])

        # If filtering by region, only use those location groups
        if region_filter != "all" and region_filter in REGION_GROUPS:
            allowed_groups = REGION_GROUPS[region_filter]
            all_locations = []
            for group_name, cities in locations.items():
                if group_name in allowed_groups and isinstance(cities, list):
                    all_locations.extend(cities)
        else:
            # Default: weighted random selection
            all_locations = []
            for group_name, cities in locations.items():
                if isinstance(cities, list):
                    weight = 3 if group_name in weights else 1
                    all_locations.extend(cities * weight)

        if not all_locations:
            return ""

        # Filter out already-used locations
        available = [loc for loc in all_locations if loc not in self._used_locations]

        # If all used, reset rotation and use full pool
        if not available:
            self._used_locations.clear()
            available = all_locations

        chosen = random.choice(available)
        self._used_locations.add(chosen)
        return chosen

    def _pick_timing(self, month_filter: str = "all") -> str:
        """Pick a random timing element.

        Args:
            month_filter: Filter to specific month ("all" for any timing)
        """
        timing = self.blocks.get("timing", {})

        # If filtering by month, return a random variant for that month
        if month_filter != "all" and month_filter in MONTH_NAMES:
            month_variants = MONTH_NAMES[month_filter]
            return random.choice(month_variants)

        # Default: weighted random selection
        all_timing = []
        for group_name, items in timing.items():
            if isinstance(items, list):
                # Weight months and years higher
                weight = 2 if group_name in ["months", "years", "months_short"] else 1
                all_timing.extend(items * weight)

        if not all_timing:
            return str(datetime.now().year + 1)

        return random.choice(all_timing)

    def _pick_type(self, category: str) -> str:
        """Pick a random event/opportunity type."""
        category_config = CATEGORY_WEIGHTS.get(category, {})

        # Use explicit_types if defined
        explicit_types = category_config.get("explicit_types", [])
        if explicit_types:
            return random.choice(explicit_types)

        # Fallback to weighted selection from blocks
        types = self.blocks.get("event_types", {})
        weights = category_config.get("types", [])

        all_types = []
        for group_name, items in types.items():
            if isinstance(items, list):
                weight = 3 if group_name in weights else 1
                all_types.extend(items * weight)

        if not all_types:
            return "open call"

        return random.choice(all_types)

    def _pick_platform(self) -> str:
        """Pick a random platform for site: searches."""
        platforms = self.blocks.get("platforms", {})

        all_platforms = []
        for group_name, items in platforms.items():
            if isinstance(items, list):
                all_platforms.extend(items)

        if not all_platforms:
            return "e-flux.com"

        return random.choice(all_platforms)

    def generate_query(
        self,
        category: str,
        pattern: str = "random",
        month_filter: str = "all",
        region_filter: str = "all",
    ) -> str:
        """Generate a single search query by combining elements.

        Patterns:
        - basic: {keyword} {type} {timing}
        - location: {keyword} {type} {location} {timing}
        - site: {keyword} {type} site:{platform}
        - full: {keyword} {type} {location} {timing}
        - action: {keyword} {action} {timing}
        - location_action: {location} {type} {action} {timing}
        - quoted: "{keyword}" "{type}" {timing}
        - region: {keyword} {type} {location}

        Args:
            category: Category for weight preferences
            pattern: Query pattern to use
            month_filter: Filter to specific month ("all" for any timing)
            region_filter: Filter to specific region ("all" for any region)
        """
        keyword = self._pick_keyword(category)
        event_type = self._pick_type(category)
        location = self._pick_location(category, region_filter)
        timing = self._pick_timing(month_filter)
        platform = self._pick_platform()

        # Get action word
        actions = self.blocks.get("event_types", {}).get("actions", ["open call"])
        action = random.choice(actions) if actions else "open call"

        patterns = {
            "basic": f"{keyword} {event_type} {timing}",
            "location": f"{keyword} {event_type} {location} {timing}",
            "site": f"{keyword} {event_type} site:{platform}",
            "full": f"{keyword} {event_type} {location} {timing}",
            "action": f"{keyword} {action} {timing}",
            "location_action": f"{location} {event_type} {action} {timing}",
            "quoted": f'"{keyword}" "{event_type}" {timing}',
            "region": f"{keyword} {event_type} {location}",
        }

        if pattern == "random":
            pattern = random.choice(list(patterns.keys()))

        query = patterns.get(pattern, patterns["basic"])

        # Clean up double spaces
        return " ".join(query.split())

    def generate_for_category(
        self,
        category: str,
        count: int = 8,
        use_history: bool = True,
        session: Optional[Session] = None,
        month_filter: str = "all",
        region_filter: str = "all",
    ) -> list[str]:
        """Generate multiple unique queries for a category.

        Args:
            category: The opportunity category
            count: Number of queries to generate
            use_history: Whether to check/update query history in database
            session: Optional SQLAlchemy session to use (avoids creating new sessions)
            month_filter: Filter to specific month ("all" for any timing)
            region_filter: Filter to specific region ("all" for any region)

        Returns:
            List of unique query strings
        """
        extra_data = {"category": category, "count": count}
        if month_filter != "all":
            extra_data["month_filter"] = month_filter
        if region_filter != "all":
            extra_data["region_filter"] = region_filter
        logger.info(
            "Generating queries for category",
            extra={"extra_data": extra_data},
        )

        # Reset rotation for fresh variety in this batch
        self.reset_rotation()

        queries = []
        attempts = 0
        max_attempts = count * 5

        # Load used hashes from database
        used_hashes = set()
        if use_history:
            if session:
                # Use provided session (avoids lock contention)
                history_entries = (
                    session.query(QueryHistory.query_hash)
                    .filter(QueryHistory.category == category)
                    .order_by(QueryHistory.used_at.desc())
                    .limit(100)
                    .all()
                )
                used_hashes = {h[0] for h in history_entries if h[0]}
            else:
                # Create new session scope
                with session_scope() as db_session:
                    history_entries = (
                        db_session.query(QueryHistory.query_hash)
                        .filter(QueryHistory.category == category)
                        .order_by(QueryHistory.used_at.desc())
                        .limit(100)
                        .all()
                    )
                    used_hashes = {h[0] for h in history_entries if h[0]}
            logger.debug(
                "Loaded query history",
                extra={"extra_data": {"category": category, "used_count": len(used_hashes)}},
            )

        while len(queries) < count and attempts < max_attempts:
            pattern = PATTERNS[attempts % len(PATTERNS)]
            query = self.generate_query(category, pattern, month_filter, region_filter)
            query_hash = get_hash(query)

            if query_hash not in used_hashes:
                queries.append(query)
                used_hashes.add(query_hash)

            attempts += 1

        # Save to history
        if use_history and queries:
            if session:
                # Use provided session
                for query in queries:
                    entry = QueryHistory(
                        category=category,
                        query_hash=get_hash(query),
                        query_text=query,
                    )
                    session.add(entry)
                # Flush to ensure data is written but don't commit
                session.flush()
            else:
                # Create new session scope
                with session_scope() as db_session:
                    for query in queries:
                        entry = QueryHistory(
                            category=category,
                            query_hash=get_hash(query),
                            query_text=query,
                        )
                        db_session.add(entry)

        logger.info(
            "Generated queries",
            extra={"extra_data": {"category": category, "generated": len(queries), "attempts": attempts}},
        )
        return queries

    def generate_all(
        self, count: int = 8, reset_history: bool = False
    ) -> dict[str, list[str]]:
        """Generate queries for all categories.

        Args:
            count: Number of queries per category
            reset_history: Whether to reset query history first

        Returns:
            Dict mapping category names to lists of queries
        """
        if reset_history:
            self.reset_history()

        results = {}
        for category in CATEGORY_WEIGHTS.keys():
            queries = self.generate_for_category(category, count)
            results[category] = queries

        return results

    def reset_history(
        self, category: Optional[str] = None, session: Optional[Session] = None
    ) -> None:
        """Reset query history.

        Args:
            category: Specific category to reset, or None for all
            session: Optional SQLAlchemy session to use
        """
        if session:
            query = session.query(QueryHistory)
            if category:
                query = query.filter(QueryHistory.category == category)
            query.delete()
            session.flush()
        else:
            with session_scope() as db_session:
                query = db_session.query(QueryHistory)
                if category:
                    query = query.filter(QueryHistory.category == category)
                query.delete()

    @staticmethod
    def get_categories() -> list[str]:
        """Get list of available categories."""
        return list(CATEGORY_WEIGHTS.keys())
