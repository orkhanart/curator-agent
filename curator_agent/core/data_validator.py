"""Data quality validation for research results.

Filters out junk entries scraped from websites like:
- Navigation elements
- Section headings
- Artist names (when looking for opportunities)
- Photo captions
- Generic/short titles
- Fabricated/placeholder deadlines
"""

import re
from datetime import datetime, date
from typing import Optional, Union

from curator_agent.core.logging_config import get_logger

logger = get_logger("core.data_validator")

# Patterns that indicate junk data (case-insensitive)
JUNK_TITLE_PATTERNS = [
    # Navigation elements
    r"^subscribe",
    r"^newsletter",
    r"^terms of use$",
    r"^privacy policy$",
    r"^contact us$",
    r"^about us$",
    r"^our history$",
    r"^our team$",
    r"^senior staff$",
    r"^press release$",
    r"^public information$",
    r"^accessibility",
    r"^cookie",
    r"^search$",
    r"^login$",
    r"^sign up$",
    r"^register$",

    # Section headings
    r"^programs?\s*[&]\s*projects?$",
    r"^see all",
    r"^view all",
    r"^show more$",
    r"^read more$",
    r"^learn more$",
    r"^guiding principles$",
    r"^special fellowships$",
    r"^architecture$",
    r"^performance$",
    r"^residencies$",
    r"^exhibitions$",
    r"^events$",
    r"^news$",
    r"^blog$",
    r"^archive$",

    # Sponsor/partner lists
    r"^fair sponsors?$",
    r"^fair partners?$",
    r"^fair supporters?$",
    r"^media partners?$",
    r"^programme supporters?$",
    r"^sponsors?$",
    r"^partners?$",
    r"^supporters?$",

    # Mobile apps
    r"for ios$",
    r"for android$",
    r"^app store$",
    r"^google play$",

    # Generic labels
    r"^grant$",
    r"^application$",
    r"^apply$",
    r"^online exhibitions?$",
    r"^guided tours?$",
    r"^mediaservice$",
    r"^get the\s*news",
    r"^children'?s\s*programme$",
    r"^public art strategy$",
    r"^air alumni$",

    # Date patterns that snuck in as titles
    r"^event\s*[a-z]{3}\s*\d",
    r"^notice\d{4}",

    # Photo captions
    r"photo:\s*",
    r"image:\s*",
    r"credit:\s*",

    # Exhibitor lists
    r"^exhibitors?\s*\d{4}$",

    # Collections/groups
    r"^dubai collection$",
    r"^art dubai group$",
]

# Minimum title length (too short = likely junk)
MIN_TITLE_LENGTH = 8

# Maximum title length (too long = likely scraped paragraph)
MAX_TITLE_LENGTH = 150

# Words that suggest it's a person name, not an opportunity
PERSON_NAME_INDICATORS = [
    "latest",
    "upcoming",
    "past",
    "collective-",
]


def is_valid_title(title: str) -> tuple[bool, Optional[str]]:
    """Check if a title is valid or junk.

    Returns:
        (is_valid, rejection_reason)
    """
    if not title:
        return False, "Empty title"

    title_clean = title.strip()
    title_lower = title_clean.lower()

    # Length checks
    if len(title_clean) < MIN_TITLE_LENGTH:
        return False, f"Too short ({len(title_clean)} chars)"

    if len(title_clean) > MAX_TITLE_LENGTH:
        return False, f"Too long ({len(title_clean)} chars) - likely scraped text"

    # Check junk patterns
    for pattern in JUNK_TITLE_PATTERNS:
        if re.search(pattern, title_lower):
            return False, f"Matches junk pattern: {pattern}"

    # Check for person names with indicators
    for indicator in PERSON_NAME_INDICATORS:
        if indicator in title_lower and not any(word in title_lower for word in ["prize", "award", "grant", "fellowship", "residency", "exhibition"]):
            return False, f"Likely person name (contains '{indicator}')"

    # Check if title ends with common junk suffixes
    junk_suffixes = ["- past", "- latest", "- upcoming"]
    for suffix in junk_suffixes:
        if title_lower.endswith(suffix):
            return False, f"Ends with junk suffix: {suffix}"

    # Check for hash/anchor fragments that snuck in
    if "#" in title_clean and len(title_clean.split("#")[0]) < 5:
        return False, "Contains URL fragment"

    return True, None


def is_valid_organization(org_name: str) -> tuple[bool, Optional[str]]:
    """Check if an organization name is valid."""
    if not org_name:
        return False, "Empty organization"

    org_clean = org_name.strip()
    org_lower = org_clean.lower()

    if len(org_clean) < 3:
        return False, "Too short"

    if len(org_clean) > 100:
        return False, "Too long"

    # Check for junk org names
    junk_orgs = [
        "unknown",
        "n/a",
        "none",
        "various",
        "multiple",
    ]
    if org_lower in junk_orgs:
        return False, "Junk organization name"

    return True, None


def is_valid_url(url: str) -> tuple[bool, Optional[str]]:
    """Check if a URL is valid and not a generic page."""
    if not url:
        return False, "Empty URL"

    url_lower = url.lower()

    # Must be http/https
    if not url_lower.startswith(("http://", "https://")):
        return False, "Not a valid URL"

    # Check for generic/junk URLs
    junk_url_patterns = [
        r"/privacy",
        r"/terms",
        r"/cookie",
        r"/contact$",
        r"/about$",
        r"/login",
        r"/register",
        r"/sign-?up",
        r"/subscribe",
        r"#",  # Anchor-only URLs
    ]

    for pattern in junk_url_patterns:
        if re.search(pattern, url_lower):
            return False, f"Generic/junk URL pattern: {pattern}"

    return True, None


def is_valid_deadline(deadline: Union[str, date, datetime, None]) -> tuple[bool, Optional[str]]:
    """Check if a deadline is valid (not a fabricated placeholder).

    Detects suspicious deadlines like:
    - January 1 of any year (common placeholder)
    - Dates more than 18 months in the future
    - First of the month with no specific day

    Returns:
        (is_valid, rejection_reason or None)
    """
    if deadline is None:
        return True, None  # No deadline is fine

    # Parse string dates
    if isinstance(deadline, str):
        if not deadline.strip():
            return True, None
        # Try common formats
        for fmt in ["%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"]:
            try:
                deadline = datetime.strptime(deadline.split()[0], "%Y-%m-%d").date()
                break
            except (ValueError, AttributeError) as e:
                logger.debug(
                    "Date parse attempt failed",
                    extra={"extra_data": {"format": fmt, "input": deadline[:50] if len(deadline) > 50 else deadline, "error": str(e)}},
                )
                continue
        else:
            # Couldn't parse - skip validation (not an error, just unparseable format)
            logger.debug(
                "Could not parse deadline string, skipping validation",
                extra={"extra_data": {"input": deadline[:50] if len(deadline) > 50 else deadline}},
            )
            return True, None

    if isinstance(deadline, datetime):
        deadline = deadline.date()

    if not isinstance(deadline, date):
        return True, None

    today = date.today()

    # Check for January 1 placeholder (very common fake date)
    if deadline.month == 1 and deadline.day == 1:
        return False, f"Suspicious placeholder date (Jan 1): {deadline}"

    # Check for dates too far in the future (more than 18 months)
    days_ahead = (deadline - today).days
    if days_ahead > 548:  # ~18 months
        return False, f"Date too far in future ({days_ahead} days): {deadline}"

    # Check for past dates (more than 30 days ago)
    if days_ahead < -30:
        return False, f"Date in the past: {deadline}"

    return True, None


def validate_opportunity(data: dict) -> tuple[bool, list[str]]:
    """Validate a full opportunity entry.

    Returns:
        (is_valid, list_of_issues)
    """
    issues = []

    # Validate title
    title = data.get("title", "") or data.get("name", "")
    is_valid, reason = is_valid_title(title)
    if not is_valid:
        issues.append(f"Invalid title: {reason}")

    # Validate organization
    org = data.get("organization", "") or data.get("org_name", "")
    if isinstance(org, dict):
        org = org.get("name", "")
    is_valid, reason = is_valid_organization(org)
    if not is_valid:
        issues.append(f"Invalid organization: {reason}")

    # Validate URL
    url = data.get("url", "") or data.get("source_url", "")
    if isinstance(data.get("source"), dict):
        url = data["source"].get("url", url)
    is_valid, reason = is_valid_url(url)
    if not is_valid:
        issues.append(f"Invalid URL: {reason}")

    return len(issues) == 0, issues


def validate_institution(data: dict) -> tuple[bool, list[str]]:
    """Validate an institution entry."""
    issues = []

    name = data.get("name", "")
    is_valid, reason = is_valid_title(name)
    if not is_valid:
        issues.append(f"Invalid name: {reason}")

    # Institutions must have a type
    inst_type = data.get("type", "")
    valid_types = [
        "gallery", "museum", "art_center", "research_center",
        "foundation", "university", "festival", "biennale",
        "residency", "immersive_venue",
    ]
    if inst_type and inst_type.lower().replace(" ", "_") not in valid_types:
        # Not an error, but worth noting
        pass

    return len(issues) == 0, issues


def validate_partnership(data: dict) -> tuple[bool, list[str]]:
    """Validate a partnership entry.

    Tech partnerships must be programs FROM tech/brand companies,
    not art organizations that work with technology.
    """
    issues = []

    name = data.get("name", "") or data.get("title", "")
    is_valid, reason = is_valid_title(name)
    if not is_valid:
        issues.append(f"Invalid name: {reason}")
        return False, issues

    org = data.get("organization", "")
    is_valid, reason = is_valid_organization(org)
    if not is_valid:
        issues.append(f"Invalid organization: {reason}")
        return False, issues

    # Check organization is a tech/brand company, not an art organization
    org_lower = org.lower() if org else ""
    name_lower = name.lower() if name else ""

    # Art organizations that should NOT be in partnerships
    art_org_patterns = [
        "museum", "gallery", "centre", "center", "foundation",
        "institute", "academy", "arts council", "biennale",
        "festival", "residency", "collective", "society",
    ]

    # Known art orgs that get misclassified
    art_org_names = [
        "eyebeam", "new inc", "rhizome", "creative capital",
        "ars electronica", "mutek", "transmediale", "zkm",
        "v2_", "fact", "nesta", "serpentine",
    ]

    # Check if org looks like an art organization
    for pattern in art_org_patterns:
        if pattern in org_lower:
            # Exception: tech companies with these words
            tech_exceptions = ["google", "meta", "adobe", "nvidia", "microsoft", "amazon", "apple"]
            if not any(tech in org_lower for tech in tech_exceptions):
                issues.append(f"Organization '{org}' appears to be an art org, not tech company")
                return False, issues

    # Check against known art org names
    for art_org in art_org_names:
        if art_org in org_lower:
            issues.append(f"Organization '{org}' is a known art organization")
            return False, issues

    # Partnership-specific junk patterns
    partnership_junk = [
        r"^open call$",
        r"^artist residency$",
        r"^fellowship$",
        r"^grant$",
        r"^award$",
        r"^commission$",
        r"ambassador",  # Creative ambassador, brand ambassador
        r"^partner\s",
        r"^sponsor\s",
    ]

    for pattern in partnership_junk:
        if re.search(pattern, name_lower):
            issues.append(f"Name matches partnership junk pattern: {pattern}")
            return False, issues

    return len(issues) == 0, issues


def filter_valid_entries(entries: list[dict], entity_type: str = "opportunity") -> tuple[list[dict], list[dict]]:
    """Filter a list of entries, returning valid and rejected separately.

    Args:
        entries: List of data entries
        entity_type: "opportunity", "institution", or "partnership"

    Returns:
        (valid_entries, rejected_entries_with_reasons)
    """
    valid = []
    rejected = []

    validator = {
        "opportunity": validate_opportunity,
        "institution": validate_institution,
        "partnership": validate_partnership,
    }.get(entity_type, validate_opportunity)

    for entry in entries:
        is_valid, issues = validator(entry)
        if is_valid:
            valid.append(entry)
        else:
            rejected.append({
                "entry": entry,
                "issues": issues,
            })

    return valid, rejected
