#!/usr/bin/env python3
"""
Merge research results into opportunities.json and optionally sync to Notion.

Usage:
    python3 merge_and_sync.py [--sync-notion] [--verbose]
"""

import json
import hashlib
import os
import sys
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional

# Project root
PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
OPPORTUNITIES_FILE = DATA_DIR / "opportunities.json"
RESEARCH_DIR = DATA_DIR / "opportunities"


def normalize_url(url: str) -> str:
    """Normalize URL for comparison."""
    if not url:
        return ""
    url = url.lower().strip()
    url = re.sub(r'^https?://', '', url)
    url = re.sub(r'^www\.', '', url)
    url = url.rstrip('/')
    return url


def normalize_text(text: str) -> str:
    """Normalize text for comparison."""
    if not text:
        return ""
    return re.sub(r'[^a-z0-9]', '', text.lower())


def generate_id(title: str, org: str, url: str) -> str:
    """Generate 8-char hash ID."""
    combined = f"{title.lower()}{org.lower()}{url.lower()}"
    return hashlib.md5(combined.encode()).hexdigest()[:8]


def parse_deadline(deadline_str: str) -> Optional[str]:
    """Parse deadline string to YYYY-MM-DD format."""
    if not deadline_str:
        return None

    # Already in correct format
    if re.match(r'^\d{4}-\d{2}-\d{2}$', deadline_str):
        return deadline_str

    # Try common formats
    formats = [
        '%Y-%m-%d',
        '%B %d, %Y',
        '%d %B %Y',
        '%m/%d/%Y',
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(deadline_str, fmt)
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            continue

    # If contains "Rolling" or similar, return None
    if any(word in deadline_str.lower() for word in ['rolling', 'ongoing', 'open', 'tbd', 'closed']):
        return None

    return None


def relevance_to_score(relevance: str) -> float:
    """Convert relevance string to numeric score."""
    mapping = {
        'high': 0.85,
        'medium': 0.55,
        'low': 0.25
    }
    return mapping.get(relevance.lower(), 0.5)


def extract_country(location: str) -> str:
    """Extract country from location string."""
    if not location:
        return "Unknown"

    # Common patterns: "City, Country" or "City, State, Country"
    parts = [p.strip() for p in location.split(',')]
    if parts:
        return parts[-1]
    return location


def convert_to_main_schema(opp: dict, category: str) -> dict:
    """Convert research format to main schema."""
    now = datetime.utcnow().isoformat() + "Z"

    # Handle organization - could be string or dict
    org_name = opp.get('organization', '')
    if isinstance(org_name, dict):
        org_name = org_name.get('name', '')

    location = opp.get('location', '')
    url = opp.get('url', '')
    title = opp.get('title', '')

    return {
        "id": generate_id(title, org_name, url),
        "notion_id": None,
        "title": title,
        "type": category.rstrip('s') if category else "opportunity",  # residencies -> residency
        "organization": {
            "name": org_name,
            "url": None,
            "location": location,
            "country": extract_country(location)
        },
        "description": opp.get('relevance_reason', ''),
        "benefits": opp.get('benefits', []),
        "tags": [],
        "dates": {
            "deadline": parse_deadline(opp.get('deadline', '')),
            "notification": None,
            "event_start": None,
            "event_end": None,
            "rolling": 'rolling' in str(opp.get('deadline', '')).lower()
        },
        "eligibility": {
            "nationality": ["any"],
            "career_stage": ["any"],
            "medium": [],
            "requirements": opp.get('eligibility', [])
        },
        "financials": {
            "fee": None,
            "compensation": None,
            "funding_amount": None,
            "covers_travel": False,
            "covers_accommodation": False,
            "covers_production": False
        },
        "relevance": {
            "score": relevance_to_score(opp.get('relevance', 'medium')),
            "matching_tags": [],
            "notes": opp.get('relevance_reason', '')
        },
        "source": {
            "url": url,
            "discovered_by": "research",
            "discovered_at": now,
            "last_checked": now
        },
        "status": "new",
        "notes": "",
        "created_at": now,
        "updated_at": now
    }


def load_main_database() -> Tuple[dict, Set[str], Set[str], Set[str]]:
    """Load main database and build indexes."""
    if not OPPORTUNITIES_FILE.exists():
        return {"_meta": {}, "opportunities": []}, set(), set(), set()

    with open(OPPORTUNITIES_FILE, 'r') as f:
        data = json.load(f)

    # Build indexes
    url_index = set()
    title_org_index = set()
    id_index = set()

    for opp in data.get('opportunities', []):
        # URL index
        if opp.get('source', {}).get('url'):
            url_index.add(normalize_url(opp['source']['url']))

        # Title + Org index
        title = normalize_text(opp.get('title', ''))
        org = opp.get('organization', {})
        org_name = org.get('name', '') if isinstance(org, dict) else str(org)
        org_name = normalize_text(org_name)
        if title and org_name:
            title_org_index.add(f"{title}|{org_name}")

        # ID index
        if opp.get('id'):
            id_index.add(opp['id'])

    return data, url_index, title_org_index, id_index


def find_research_files() -> List[Path]:
    """Find all research output JSON files."""
    files = []
    if RESEARCH_DIR.exists():
        for f in RESEARCH_DIR.glob('**/*.json'):
            files.append(f)
    return files


def extract_opportunities(data: dict) -> List[Tuple[dict, str]]:
    """Extract opportunities from research file, returning (opp, category) tuples."""
    results = []

    opps = data.get('opportunities', {})

    # Nested format: {"opportunities": {"residencies": [...], "grants": [...]}}
    if isinstance(opps, dict):
        for category, items in opps.items():
            if isinstance(items, list):
                for item in items:
                    results.append((item, category))

    # Flat format: {"opportunities": [...]}
    elif isinstance(opps, list):
        for item in opps:
            category = item.get('type', 'opportunity')
            results.append((item, category))

    return results


def is_duplicate(opp: dict, url_index: Set[str], title_org_index: Set[str], id_index: Set[str]) -> Tuple[bool, str]:
    """Check if opportunity is a duplicate. Returns (is_dup, reason)."""

    # Check URL
    url = normalize_url(opp.get('url', ''))
    if url and url in url_index:
        return True, "URL match"

    # Check title + org
    title = normalize_text(opp.get('title', ''))
    org = opp.get('organization', '')
    if isinstance(org, dict):
        org = org.get('name', '')
    org = normalize_text(str(org))

    if title and org:
        key = f"{title}|{org}"
        if key in title_org_index:
            return True, "title+org match"

    return False, ""


def merge_opportunities(verbose: bool = False) -> dict:
    """Main merge function. Returns stats."""
    stats = {
        'files_processed': 0,
        'added': 0,
        'duplicates': 0,
        'errors': 0,
        'new_entries': [],
        'duplicate_entries': []
    }

    # Load main database
    main_data, url_index, title_org_index, id_index = load_main_database()

    # Find research files
    research_files = find_research_files()

    for filepath in research_files:
        try:
            with open(filepath, 'r') as f:
                research_data = json.load(f)

            stats['files_processed'] += 1

            # Extract opportunities
            opportunities = extract_opportunities(research_data)

            for opp, category in opportunities:
                is_dup, reason = is_duplicate(opp, url_index, title_org_index, id_index)

                if is_dup:
                    stats['duplicates'] += 1
                    stats['duplicate_entries'].append({
                        'title': opp.get('title', 'Unknown'),
                        'reason': reason
                    })
                    if verbose:
                        print(f"  SKIP (duplicate): {opp.get('title', 'Unknown')} - {reason}")
                else:
                    # Convert and add
                    new_opp = convert_to_main_schema(opp, category)

                    # Update indexes
                    url = normalize_url(new_opp['source']['url'])
                    if url:
                        url_index.add(url)

                    title = normalize_text(new_opp['title'])
                    org = normalize_text(new_opp['organization']['name'])
                    if title and org:
                        title_org_index.add(f"{title}|{org}")

                    id_index.add(new_opp['id'])

                    # Add to main data
                    main_data['opportunities'].append(new_opp)
                    stats['added'] += 1
                    stats['new_entries'].append({
                        'title': new_opp['title'],
                        'type': new_opp['type'],
                        'org': new_opp['organization']['name']
                    })

                    if verbose:
                        print(f"  ADD: {new_opp['title']}")

        except json.JSONDecodeError as e:
            stats['errors'] += 1
            if verbose:
                print(f"  ERROR: Invalid JSON in {filepath}: {e}")
        except Exception as e:
            stats['errors'] += 1
            if verbose:
                print(f"  ERROR: Failed to process {filepath}: {e}")

    # Update metadata
    main_data['_meta']['last_updated'] = datetime.now().strftime('%Y-%m-%d')
    main_data['_meta']['total_count'] = len(main_data['opportunities'])
    main_data['_meta']['last_merge'] = datetime.utcnow().isoformat() + "Z"

    # Save
    with open(OPPORTUNITIES_FILE, 'w') as f:
        json.dump(main_data, f, indent=2)

    stats['total'] = len(main_data['opportunities'])
    return stats


def print_report(stats: dict):
    """Print merge report."""
    print("\n" + "=" * 50)
    print("MERGE COMPLETE")
    print("=" * 50)
    print(f"\nFiles Processed: {stats['files_processed']}")
    print(f"\nResults:")
    print(f"  Added:      {stats['added']} new opportunities")
    print(f"  Duplicates: {stats['duplicates']} skipped")
    print(f"  Errors:     {stats['errors']}")
    print(f"  Total:      {stats['total']} in database")

    if stats['new_entries']:
        print(f"\nNEW ENTRIES ADDED:")
        for i, entry in enumerate(stats['new_entries'][:10], 1):
            print(f"  {i}. {entry['title']}")
            print(f"     Type: {entry['type']} | Org: {entry['org']}")
        if len(stats['new_entries']) > 10:
            print(f"  ... and {len(stats['new_entries']) - 10} more")

    if stats['duplicate_entries']:
        print(f"\nDUPLICATES SKIPPED:")
        for entry in stats['duplicate_entries'][:5]:
            print(f"  - {entry['title']} ({entry['reason']})")
        if len(stats['duplicate_entries']) > 5:
            print(f"  ... and {len(stats['duplicate_entries']) - 5} more")

    print("\n" + "=" * 50)


def main():
    verbose = '--verbose' in sys.argv or '-v' in sys.argv
    sync_notion = '--sync-notion' in sys.argv

    print("Starting merge process...")
    stats = merge_opportunities(verbose=verbose)
    print_report(stats)

    if sync_notion and stats['added'] > 0:
        print("\nNote: Run /sync-notion in Claude Code to push new entries to Notion")

    return 0 if stats['errors'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
