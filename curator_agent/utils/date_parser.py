"""Flexible date parsing utilities with validation."""

import logging
import re
from datetime import datetime, date, timedelta
from typing import Optional, Union

from dateutil import parser as dateutil_parser
from dateutil.relativedelta import relativedelta


logger = logging.getLogger(__name__)


# Words that indicate rolling/ongoing deadlines
ROLLING_KEYWORDS = [
    "rolling",
    "ongoing",
    "open",
    "tbd",
    "closed",
    "continuous",
    "no deadline",
    "year-round",
    "anytime",
]

# Patterns that look like durations, not dates
DURATION_PATTERNS = [
    r"\d+\s*-\s*\d+\s*(days?|weeks?|months?)",  # "2-3 days"
    r"(a few|several|some|couple of?)\s*(days?|weeks?|months?)",  # "a few days"
    r"(within|about|around|approximately)\s*\d+\s*(days?|weeks?|months?)",  # "within 3 days"
]

# Reasonable date bounds for validation
MIN_VALID_YEAR = datetime.now().year - 1  # 1 year ago
MAX_VALID_YEAR = datetime.now().year + 5  # 5 years ahead


def parse_deadline(
    deadline_str: Optional[str], default_year: Optional[int] = None
) -> Optional[date]:
    """Parse deadline string to date object.

    Handles various formats:
    - YYYY-MM-DD
    - Month DD, YYYY (e.g., January 15, 2026)
    - DD Month YYYY (e.g., 15 January 2026)
    - MM/DD/YYYY
    - Month DD (assumes current/next year)
    - Natural language (via dateutil)

    Returns None for rolling/ongoing deadlines or invalid input.
    """
    if not deadline_str:
        return None

    deadline_str = deadline_str.strip()

    # Check for rolling/ongoing keywords
    deadline_lower = deadline_str.lower()
    if any(keyword in deadline_lower for keyword in ROLLING_KEYWORDS):
        return None

    # Already in correct format
    if re.match(r"^\d{4}-\d{2}-\d{2}$", deadline_str):
        try:
            return datetime.strptime(deadline_str, "%Y-%m-%d").date()
        except ValueError:
            pass

    # Common explicit formats to try first
    formats = [
        "%Y-%m-%d",
        "%B %d, %Y",  # January 15, 2026
        "%b %d, %Y",  # Jan 15, 2026
        "%d %B %Y",  # 15 January 2026
        "%d %b %Y",  # 15 Jan 2026
        "%m/%d/%Y",  # 01/15/2026
        "%d/%m/%Y",  # 15/01/2026
        "%Y/%m/%d",  # 2026/01/15
        "%B %d",  # January 15 (no year)
        "%b %d",  # Jan 15 (no year)
        "%d %B",  # 15 January (no year)
        "%d %b",  # 15 Jan (no year)
    ]

    for fmt in formats:
        try:
            parsed = datetime.strptime(deadline_str, fmt)

            # If no year in format, determine appropriate year
            if "%Y" not in fmt and "%y" not in fmt:
                if default_year:
                    parsed = parsed.replace(year=default_year)
                else:
                    # Use current year, or next year if date has passed
                    today = datetime.now()
                    parsed = parsed.replace(year=today.year)
                    if parsed.date() < today.date():
                        parsed = parsed.replace(year=today.year + 1)

            return parsed.date()
        except ValueError:
            continue

    # Check if this looks like a duration rather than a date
    if _looks_like_duration(deadline_str):
        logger.debug("Skipping duration-like string: %s", deadline_str)
        return None

    # Fall back to dateutil for natural language parsing
    try:
        parsed = dateutil_parser.parse(deadline_str, fuzzy=True)

        # Validate the parsed date is reasonable
        is_valid, error = validate_parsed_date(parsed)
        if not is_valid:
            logger.warning("Fuzzy parse produced invalid date from '%s': %s", deadline_str, error)
            return None

        # If year is missing (defaults to current year), adjust if needed
        if str(datetime.now().year) not in deadline_str:
            today = datetime.now()
            if parsed.date() < today.date():
                parsed = parsed.replace(year=parsed.year + 1)
                # Re-validate after adjustment
                is_valid, error = validate_parsed_date(parsed)
                if not is_valid:
                    logger.warning("Adjusted date still invalid: %s", error)
                    return None

        return parsed.date()
    except (ValueError, TypeError):
        pass

    return None


def validate_parsed_date(
    dt: Union[date, datetime], context: str = "deadline"
) -> tuple[bool, Optional[str]]:
    """Validate a parsed date is within reasonable bounds.

    Args:
        dt: The date/datetime to validate
        context: What the date represents (for error messages)

    Returns:
        Tuple of (is_valid, error_message)
    """
    if isinstance(dt, datetime):
        dt = dt.date()

    year = dt.year

    if year < MIN_VALID_YEAR:
        return False, f"{context} year {year} is too far in the past (min: {MIN_VALID_YEAR})"

    if year > MAX_VALID_YEAR:
        return False, f"{context} year {year} is too far in the future (max: {MAX_VALID_YEAR})"

    return True, None


def _looks_like_duration(text: str) -> bool:
    """Check if text looks like a duration rather than a date.

    This prevents fuzzy parsing from misinterpreting strings like
    "2-3 days" as "February 3rd".

    Args:
        text: Text to check

    Returns:
        True if text appears to be a duration
    """
    if not text:
        return False

    text_lower = text.lower()

    for pattern in DURATION_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return True

    return False


def format_date(dt: Optional[Union[date, datetime]], fmt: str = "%Y-%m-%d") -> Optional[str]:
    """Format date/datetime to string."""
    if dt is None:
        return None

    if isinstance(dt, datetime):
        dt = dt.date()

    return dt.strftime(fmt)


def days_until(dt: Optional[Union[date, datetime, str]]) -> Optional[int]:
    """Calculate days until a date.

    Returns:
        Positive number if date is in the future
        Negative number if date is in the past
        None if date is invalid
    """
    if dt is None:
        return None

    if isinstance(dt, str):
        dt = parse_deadline(dt)
        if dt is None:
            return None

    if isinstance(dt, datetime):
        dt = dt.date()

    today = date.today()
    delta = dt - today
    return delta.days


def is_rolling(deadline_str: Optional[str]) -> bool:
    """Check if deadline string indicates a rolling deadline."""
    if not deadline_str:
        return False

    deadline_lower = deadline_str.lower()
    return any(keyword in deadline_lower for keyword in ROLLING_KEYWORDS)


def get_deadline_urgency(deadline: Optional[Union[date, datetime, str]]) -> str:
    """Get urgency level for a deadline.

    Returns:
        - "CRITICAL": 0-7 days
        - "URGENT": 8-14 days
        - "UPCOMING": 15-30 days
        - "TRACKED": 31-90 days
        - "FUTURE": >90 days
        - "PASSED": deadline passed
        - "NONE": no deadline
    """
    days = days_until(deadline)

    if days is None:
        return "NONE"

    if days < 0:
        return "PASSED"
    elif days <= 7:
        return "CRITICAL"
    elif days <= 14:
        return "URGENT"
    elif days <= 30:
        return "UPCOMING"
    elif days <= 90:
        return "TRACKED"
    else:
        return "FUTURE"


def format_relative_date(dt: Optional[Union[date, datetime, str]]) -> str:
    """Format date as relative string (e.g., '3 days', 'in 2 weeks')."""
    days = days_until(dt)

    if days is None:
        return "No deadline"

    if days < 0:
        abs_days = abs(days)
        if abs_days == 1:
            return "Yesterday"
        elif abs_days < 7:
            return f"{abs_days} days ago"
        elif abs_days < 30:
            weeks = abs_days // 7
            return f"{weeks} week{'s' if weeks > 1 else ''} ago"
        else:
            return format_date(dt if not isinstance(dt, str) else parse_deadline(dt), "%b %d")

    if days == 0:
        return "Today"
    elif days == 1:
        return "Tomorrow"
    elif days < 7:
        return f"In {days} days"
    elif days < 30:
        weeks = days // 7
        return f"In {weeks} week{'s' if weeks > 1 else ''}"
    elif days < 90:
        # Return formatted date
        parsed = dt if not isinstance(dt, str) else parse_deadline(dt)
        return format_date(parsed, "%b %d")
    else:
        parsed = dt if not isinstance(dt, str) else parse_deadline(dt)
        return format_date(parsed, "%b %d, %Y")
