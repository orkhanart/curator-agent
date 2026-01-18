"""URL normalization utilities."""

import logging
import re
from typing import Optional
from urllib.parse import urlparse, urlunparse

from curator_agent.core.exceptions import ParseError


logger = logging.getLogger(__name__)


def normalize_url(url: Optional[str]) -> str:
    """Normalize URL for comparison.

    - Removes http/https scheme
    - Removes www. prefix
    - Removes trailing slashes
    - Lowercases
    - Removes common tracking parameters
    """
    if not url:
        return ""

    url = url.lower().strip()

    # Remove scheme
    url = re.sub(r"^https?://", "", url)

    # Remove www.
    url = re.sub(r"^www\.", "", url)

    # Remove trailing slash
    url = url.rstrip("/")

    # Remove common tracking parameters
    url = re.sub(r"[?&](utm_[^&]*|fbclid|gclid|ref|source)=[^&]*", "", url)

    # Clean up any remaining empty query string
    url = re.sub(r"\?$", "", url)

    return url


def extract_domain(url: Optional[str]) -> str:
    """Extract domain from URL."""
    if not url:
        return ""

    # Add scheme if missing for parsing
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        parsed = urlparse(url)
        domain = parsed.netloc
        # Remove www.
        domain = re.sub(r"^www\.", "", domain)
        return domain.lower()
    except (ValueError, AttributeError) as e:
        logger.debug("Failed to extract domain from URL '%s': %s", url, e)
        return ""


def is_valid_url(url: Optional[str]) -> bool:
    """Check if URL is valid."""
    if not url:
        return False

    # Add scheme if missing
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except (ValueError, AttributeError):
        return False


def ensure_scheme(url: Optional[str], scheme: str = "https") -> str:
    """Ensure URL has a scheme."""
    if not url:
        return ""

    url = url.strip()

    if not url.startswith(("http://", "https://")):
        return f"{scheme}://{url}"

    return url


def clean_url(url: Optional[str]) -> str:
    """Clean and standardize URL.

    - Ensures https scheme
    - Removes trailing slashes
    - Removes fragment
    """
    if not url:
        return ""

    url = ensure_scheme(url.strip())

    try:
        parsed = urlparse(url)
        # Remove fragment, keep everything else
        clean = urlunparse(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path.rstrip("/"),
                parsed.params,
                parsed.query,
                "",  # No fragment
            )
        )
        return clean
    except (ValueError, AttributeError) as e:
        logger.debug("Failed to clean URL '%s': %s", url, e)
        return url


def urls_match(url1: Optional[str], url2: Optional[str]) -> bool:
    """Check if two URLs point to the same resource."""
    if not url1 or not url2:
        return False

    return normalize_url(url1) == normalize_url(url2)
