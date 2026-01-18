#!/usr/bin/env python3
"""
Check for opportunities that haven't been synced to Notion.
Creates a flag file if there are unsynced entries.
"""

import json
from pathlib import Path

PROJECT_DIR = Path(__file__).parent.parent
OPPORTUNITIES_FILE = PROJECT_DIR / "data" / "opportunities.json"
UNSYNCED_FLAG = PROJECT_DIR / "logs" / "unsynced_count.txt"


def check_unsynced():
    """Check for unsynced opportunities and create flag file."""
    if not OPPORTUNITIES_FILE.exists():
        return 0

    with open(OPPORTUNITIES_FILE, 'r') as f:
        data = json.load(f)

    unsynced = [
        opp for opp in data.get('opportunities', [])
        if not opp.get('notion_id') and opp.get('status') != 'dismissed'
    ]

    # Write count to flag file
    UNSYNCED_FLAG.parent.mkdir(parents=True, exist_ok=True)
    with open(UNSYNCED_FLAG, 'w') as f:
        f.write(str(len(unsynced)))

    return len(unsynced)


if __name__ == '__main__':
    count = check_unsynced()
    if count > 0:
        print(f"[NOTION SYNC NEEDED] {count} opportunities not yet synced to Notion. Run /sync-notion")
