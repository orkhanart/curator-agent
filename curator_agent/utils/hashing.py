"""Hashing and normalization utilities."""

import hashlib
import re
from typing import Optional


def generate_id(title: str, org: str, url: str) -> str:
    """Generate 8-char hash ID from title, organization, and URL."""
    combined = f"{title.lower()}{org.lower()}{url.lower()}"
    return hashlib.md5(combined.encode()).hexdigest()[:8]


def get_hash(text: str, length: int = 8) -> str:
    """Generate short hash for deduplication."""
    return hashlib.md5(text.encode()).hexdigest()[:length]


def normalize_text(text: Optional[str]) -> str:
    """Normalize text for comparison.

    Removes all non-alphanumeric characters and converts to lowercase.
    """
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def similarity_score(text1: str, text2: str) -> float:
    """Calculate simple similarity score between two strings.

    Returns a value between 0.0 (no match) and 1.0 (exact match).
    """
    if not text1 or not text2:
        return 0.0

    t1 = normalize_text(text1)
    t2 = normalize_text(text2)

    if t1 == t2:
        return 1.0

    # Check if one contains the other
    if t1 in t2 or t2 in t1:
        shorter = min(len(t1), len(t2))
        longer = max(len(t1), len(t2))
        return shorter / longer if longer > 0 else 0.0

    # Simple character-based similarity
    common = set(t1) & set(t2)
    total = set(t1) | set(t2)

    return len(common) / len(total) if total else 0.0
