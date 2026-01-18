#!/usr/bin/env python3
"""
generate_queries.py - Dynamic Search Query Generator

Generates varied search queries by randomly combining:
- Keywords (from artist profile)
- Locations (cities, regions, countries)
- Timing (months, seasons, years)
- Event types (residency, grant, festival, etc.)
- Platforms (for site: operator searches)

Usage:
    python scripts/generate_queries.py                    # Generate for all categories
    python scripts/generate_queries.py residencies        # Generate for specific category
    python scripts/generate_queries.py --count 10         # Generate 10 queries per category
    python scripts/generate_queries.py --output json      # Output as JSON
    python scripts/generate_queries.py --reset-history    # Clear query history
"""

import argparse
import json
import random
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

# Configuration
PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
BLOCKS_FILE = DATA_DIR / "query_blocks.yaml"
HISTORY_FILE = DATA_DIR / "query_history.json"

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
    "may": ["May 2026"],  # May is same short and long
    "june": ["June 2026", "Jun 2026"],
    "july": ["July 2026", "Jul 2026"],
    "august": ["August 2026", "Aug 2026"],
    "september": ["September 2026", "Sep 2026"],
    "october": ["October 2026", "Oct 2026"],
    "november": ["November 2026", "Nov 2026"],
    "december": ["December 2026", "Dec 2026"],
}

# Category-specific weights (which keyword groups to prioritize)
# Now includes explicit type terms to ensure category-appropriate results
CATEGORY_WEIGHTS = {
    "residencies": {
        "keywords": ["primary", "technical", "crossover"],
        "types": ["primary"],
        "locations": ["europe_major", "north_america", "gulf", "asia"],
        "explicit_types": ["residency", "artist residency", "artist-in-residence", "studio program", "artist program"],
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
        "explicit_types": ["exhibition", "solo exhibition", "group exhibition", "open call", "gallery exhibition"],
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
    "conferences": {
        "keywords": ["technical", "crossover", "emerging"],
        "types": ["events", "academic"],
        "locations": ["europe_major", "north_america", "asia"],
        "explicit_types": ["conference", "symposium", "summit", "workshop", "artist talk"],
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
        "explicit_types": ["gallery", "gallery exhibition", "gallery representation", "open call"],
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
        "explicit_types": ["tech residency", "artist collaboration", "creative technologist", "innovation lab", "brand partnership"],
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
        "explicit_types": ["art center", "arts center", "cultural center", "media center"],
    },
}


def load_blocks() -> dict:
    """Load query building blocks from YAML file."""
    with open(BLOCKS_FILE, "r") as f:
        content = f.read()
        # Split by --- and parse each document
        docs = list(yaml.safe_load_all(content))
        # Merge all documents into one dict
        blocks = {}
        for doc in docs:
            if doc:
                blocks.update(doc)
        return blocks


def load_history() -> dict:
    """Load query history to avoid repetition."""
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    return {"queries": [], "combinations": {}, "last_updated": None}


def save_history(history: dict):
    """Save query history."""
    history["last_updated"] = datetime.now().isoformat()
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


def get_hash(query: str) -> str:
    """Generate short hash for query deduplication."""
    return hashlib.md5(query.encode()).hexdigest()[:8]


def pick_random(blocks: dict, category: str, block_type: str, count: int = 1) -> list:
    """
    Pick random items from a block type, weighted by category preferences.
    """
    weights = CATEGORY_WEIGHTS.get(category, {})
    preferred_groups = weights.get(block_type, [])

    # Collect all items from preferred groups
    items = []
    block_data = blocks.get(block_type, {})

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
    return list(set(items[:count * 3]))[:count]  # Dedupe and limit


def pick_location(blocks: dict, category: str, region_filter: str = "all") -> str:
    """
    Pick a random location (city, region, or country).

    Args:
        blocks: Query building blocks
        category: Category for weight preferences
        region_filter: Filter to specific region ("all" for any region)
    """
    locations = blocks.get("locations", {})
    weights = CATEGORY_WEIGHTS.get(category, {}).get("locations", [])

    # If filtering by region, only use those location groups
    if region_filter != "all" and region_filter in REGION_GROUPS:
        allowed_groups = REGION_GROUPS[region_filter]
        all_locations = []
        for group_name, cities in locations.items():
            if group_name in allowed_groups and isinstance(cities, list):
                all_locations.extend(cities)
        if all_locations:
            return random.choice(all_locations)
        return ""

    # Default: Collect from preferred location groups with weighting
    all_locations = []
    for group_name, cities in locations.items():
        if isinstance(cities, list):
            weight = 3 if group_name in weights else 1
            all_locations.extend(cities * weight)

    if not all_locations:
        return ""

    return random.choice(all_locations)


def pick_timing(blocks: dict, month_filter: str = "all") -> str:
    """
    Pick a random timing element.

    Args:
        blocks: Query building blocks
        month_filter: Filter to specific month ("all" for any timing)
    """
    timing = blocks.get("timing", {})

    # If filtering by month, return a random variant for that month
    if month_filter != "all" and month_filter in MONTH_NAMES:
        month_variants = MONTH_NAMES[month_filter]
        return random.choice(month_variants)

    # Default: Flatten all timing options with weighting
    all_timing = []
    for group_name, items in timing.items():
        if isinstance(items, list):
            # Weight months and years higher
            weight = 2 if group_name in ["months", "years", "months_short"] else 1
            all_timing.extend(items * weight)

    if not all_timing:
        return "2026"

    return random.choice(all_timing)


def pick_type(blocks: dict, category: str) -> str:
    """Pick a random event/opportunity type - prioritizes explicit types for category."""
    category_config = CATEGORY_WEIGHTS.get(category, {})

    # Use explicit_types if defined (strongly preferred for category accuracy)
    explicit_types = category_config.get("explicit_types", [])
    if explicit_types:
        return random.choice(explicit_types)

    # Fallback to weighted selection from blocks
    types = blocks.get("event_types", {})
    weights = category_config.get("types", [])

    all_types = []
    for group_name, items in types.items():
        if isinstance(items, list):
            weight = 3 if group_name in weights else 1
            all_types.extend(items * weight)

    if not all_types:
        return "open call"

    return random.choice(all_types)


def pick_platform(blocks: dict) -> str:
    """Pick a random platform for site: searches."""
    platforms = blocks.get("platforms", {})

    all_platforms = []
    for group_name, items in platforms.items():
        if isinstance(items, list):
            all_platforms.extend(items)

    if not all_platforms:
        return "e-flux.com"

    return random.choice(all_platforms)


def pick_keyword(blocks: dict, category: str) -> str:
    """Pick a random keyword."""
    keywords = blocks.get("keywords", {})
    weights = CATEGORY_WEIGHTS.get(category, {}).get("keywords", [])

    all_keywords = []
    for group_name, items in keywords.items():
        if isinstance(items, list):
            weight = 3 if group_name in weights else 1
            all_keywords.extend(items * weight)

    if not all_keywords:
        return "digital art"

    return random.choice(all_keywords)


def generate_query(
    blocks: dict,
    category: str,
    pattern: str = "random",
    month_filter: str = "all",
    region_filter: str = "all"
) -> str:
    """
    Generate a single search query by combining elements.

    Patterns:
    - basic: {keyword} {type} {timing}
    - location: {keyword} {type} {location} {timing}
    - site: {keyword} {type} site:{platform}
    - full: {keyword} {type} {location} {timing}
    - action: {keyword} {action} {timing}

    Args:
        blocks: Query building blocks
        category: Category for weight preferences
        pattern: Query pattern to use
        month_filter: Filter to specific month ("all" for any timing)
        region_filter: Filter to specific region ("all" for any region)
    """
    keyword = pick_keyword(blocks, category)
    event_type = pick_type(blocks, category)
    location = pick_location(blocks, category, region_filter)
    timing = pick_timing(blocks, month_filter)
    platform = pick_platform(blocks)

    # Get action word
    actions = blocks.get("event_types", {}).get("actions", ["open call"])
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


def generate_queries_for_category(
    blocks: dict,
    category: str,
    count: int = 8,
    history: Optional[dict] = None,
    month_filter: str = "all",
    region_filter: str = "all"
) -> list:
    """
    Generate multiple unique queries for a category.

    Args:
        blocks: Query building blocks
        category: Category for weight preferences
        count: Number of queries to generate
        history: Query history for deduplication
        month_filter: Filter to specific month ("all" for any timing)
        region_filter: Filter to specific region ("all" for any region)
    """
    queries = []
    attempts = 0
    max_attempts = count * 5

    used_hashes = set()
    if history:
        used_hashes = set(history.get("combinations", {}).get(category, []))

    patterns = ["basic", "location", "site", "full", "action", "location_action", "quoted", "region"]

    while len(queries) < count and attempts < max_attempts:
        pattern = patterns[attempts % len(patterns)]
        query = generate_query(blocks, category, pattern, month_filter, region_filter)
        query_hash = get_hash(query)

        if query_hash not in used_hashes:
            queries.append(query)
            used_hashes.add(query_hash)

        attempts += 1

    return queries


def generate_all(
    count: int = 8,
    reset_history: bool = False,
    month_filter: str = "all",
    region_filter: str = "all"
) -> dict:
    """
    Generate queries for all categories.

    Args:
        count: Number of queries per category
        reset_history: Clear query history before generating
        month_filter: Filter to specific month ("all" for any timing)
        region_filter: Filter to specific region ("all" for any region)
    """
    blocks = load_blocks()
    history = {"queries": [], "combinations": {}} if reset_history else load_history()

    results = {}

    for category in CATEGORY_WEIGHTS.keys():
        queries = generate_queries_for_category(
            blocks, category, count, history, month_filter, region_filter
        )
        results[category] = queries

        # Update history
        if category not in history["combinations"]:
            history["combinations"][category] = []
        history["combinations"][category].extend([get_hash(q) for q in queries])

        # Keep history manageable (last 100 per category)
        history["combinations"][category] = history["combinations"][category][-100:]

    save_history(history)
    return results


def print_queries(results: dict, output_format: str = "text"):
    """Print generated queries."""
    if output_format == "json":
        print(json.dumps(results, indent=2))
    else:
        for category, queries in results.items():
            print(f"\n{'='*60}")
            print(f"  {category.upper()}")
            print(f"{'='*60}")
            for i, query in enumerate(queries, 1):
                print(f"  {i}. {query}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Generate search queries for art opportunity research")
    parser.add_argument("category", nargs="?", help="Specific category to generate for")
    parser.add_argument("--count", "-c", type=int, default=8, help="Number of queries per category")
    parser.add_argument("--output", "-o", choices=["text", "json"], default="text", help="Output format")
    parser.add_argument("--reset-history", action="store_true", help="Clear query history")
    parser.add_argument("--list-categories", action="store_true", help="List available categories")
    parser.add_argument("--month", "-m",
        choices=["all", "january", "february", "march", "april", "may", "june",
                 "july", "august", "september", "october", "november", "december"],
        default="all", help="Filter by month (or 'all' for any)")
    parser.add_argument("--region", "-r",
        choices=["all", "europe", "north_america", "asia", "gulf", "mena",
                 "latin_america", "oceania", "africa"],
        default="all", help="Filter by region (or 'all' for any)")

    args = parser.parse_args()

    if args.list_categories:
        print("Available categories:")
        for cat in CATEGORY_WEIGHTS.keys():
            print(f"  - {cat}")
        return

    blocks = load_blocks()
    history = {"queries": [], "combinations": {}} if args.reset_history else load_history()

    if args.category:
        if args.category not in CATEGORY_WEIGHTS:
            print(f"Unknown category: {args.category}")
            print(f"Available: {', '.join(CATEGORY_WEIGHTS.keys())}")
            return

        queries = generate_queries_for_category(
            blocks, args.category, args.count, history, args.month, args.region
        )
        results = {args.category: queries}

        # Update history
        if args.category not in history["combinations"]:
            history["combinations"][args.category] = []
        history["combinations"][args.category].extend([get_hash(q) for q in queries])
        save_history(history)
    else:
        results = generate_all(args.count, args.reset_history, args.month, args.region)

    print_queries(results, args.output)


if __name__ == "__main__":
    main()
