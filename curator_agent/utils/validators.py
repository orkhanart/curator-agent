"""Input validation utilities for security and data integrity."""

import re
from typing import NamedTuple
from urllib.parse import urlparse

from curator_agent.core.exceptions import ValidationError


class URLValidationResult(NamedTuple):
    """Result of URL validation."""

    is_valid: bool
    normalized_url: str | None
    error: str | None


# Blocklist of suspicious TLDs (often used for phishing/malware)
BLOCKED_TLDS = {".zip", ".mov", ".exe", ".app", ".cmd", ".bat", ".scr"}

# Blocked domains (localhost, private networks)
BLOCKED_DOMAINS = {
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "10.0.0.0",
    "192.168.0.0",
    "172.16.0.0",
}

# Blocked domain patterns (private networks, metadata endpoints)
BLOCKED_DOMAIN_PATTERNS = [
    r"^10\.\d+\.\d+\.\d+$",  # 10.x.x.x
    r"^192\.168\.\d+\.\d+$",  # 192.168.x.x
    r"^172\.(1[6-9]|2\d|3[01])\.\d+\.\d+$",  # 172.16-31.x.x
    r"^169\.254\.\d+\.\d+$",  # Link-local
    r"metadata\.google\.internal",  # GCP metadata
    r"instance-data",  # AWS metadata
]

# Allowed URL schemes
ALLOWED_SCHEMES = {"http", "https"}

# Art/culture related TLDs that should be allowed
ART_TLDS = {".art", ".museum", ".gallery", ".design", ".studio"}


def validate_url(url: str, allow_art_tlds: bool = True) -> URLValidationResult:
    """Validate and normalize a URL.

    Performs security checks:
    - Validates URL structure
    - Blocks private/internal networks (SSRF prevention)
    - Blocks suspicious TLDs
    - Ensures valid domain format

    Args:
        url: URL to validate
        allow_art_tlds: Whether to allow art-related TLDs

    Returns:
        URLValidationResult with validation status and normalized URL
    """
    if not url or not isinstance(url, str):
        return URLValidationResult(False, None, "URL is empty or not a string")

    url = url.strip()

    # Add scheme if missing
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    try:
        parsed = urlparse(url)
    except Exception as e:
        return URLValidationResult(False, None, f"URL parse error: {e}")

    # Check scheme
    if parsed.scheme not in ALLOWED_SCHEMES:
        return URLValidationResult(False, None, f"Invalid scheme: {parsed.scheme}")

    # Must have a hostname
    if not parsed.hostname:
        return URLValidationResult(False, None, "Missing hostname")

    hostname = parsed.hostname.lower()

    # Check for blocked domains
    if hostname in BLOCKED_DOMAINS:
        return URLValidationResult(False, None, f"Blocked domain: {hostname}")

    # Check for blocked domain patterns (private IPs, metadata endpoints)
    for pattern in BLOCKED_DOMAIN_PATTERNS:
        if re.search(pattern, hostname):
            return URLValidationResult(
                False, None, f"Blocked domain pattern: {hostname}"
            )

    # Check for blocked TLDs
    for tld in BLOCKED_TLDS:
        if hostname.endswith(tld):
            return URLValidationResult(False, None, f"Blocked TLD: {tld}")

    # Check for valid domain format (must have at least one dot, unless localhost-like)
    if "." not in hostname:
        return URLValidationResult(False, None, "Invalid domain format (no TLD)")

    # Validate TLD is reasonable (at least 2 chars)
    tld = "." + hostname.split(".")[-1]
    if len(tld) < 3:  # .xx minimum
        return URLValidationResult(False, None, f"Invalid TLD: {tld}")

    # Normalize and return
    normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    if parsed.query:
        normalized += f"?{parsed.query}"

    # Remove trailing slash for consistency
    normalized = normalized.rstrip("/")

    return URLValidationResult(True, normalized, None)


def validate_url_strict(url: str) -> str:
    """Validate URL and return normalized version, or raise ValidationError.

    Args:
        url: URL to validate

    Returns:
        Normalized URL string

    Raises:
        ValidationError: If URL is invalid
    """
    result = validate_url(url)
    if not result.is_valid:
        raise ValidationError(
            f"Invalid URL: {result.error}",
            context={"url": url},
            recovery_hint="Please provide a valid HTTP/HTTPS URL",
        )
    return result.normalized_url


def is_safe_redirect(original_url: str, redirect_url: str) -> bool:
    """Check if a redirect is safe (same domain or trusted).

    Prevents open redirect vulnerabilities.

    Args:
        original_url: The original URL that was requested
        redirect_url: The URL being redirected to

    Returns:
        True if redirect is safe, False otherwise
    """
    try:
        original_parsed = urlparse(original_url)
        redirect_parsed = urlparse(redirect_url)

        original_domain = original_parsed.hostname or ""
        redirect_domain = redirect_parsed.hostname or ""

        # Same domain is always safe
        if original_domain == redirect_domain:
            return True

        # Same parent domain (e.g., www.example.com -> example.com)
        original_parts = original_domain.split(".")
        redirect_parts = redirect_domain.split(".")

        if len(original_parts) >= 2 and len(redirect_parts) >= 2:
            original_base = ".".join(original_parts[-2:])
            redirect_base = ".".join(redirect_parts[-2:])
            if original_base == redirect_base:
                return True

        # Validate the redirect URL itself
        result = validate_url(redirect_url)
        return result.is_valid

    except Exception:
        return False


def sanitize_filename(filename: str, max_length: int = 255) -> str:
    """Sanitize a filename for safe filesystem use.

    Args:
        filename: The filename to sanitize
        max_length: Maximum allowed length

    Returns:
        Sanitized filename
    """
    if not filename:
        return "unnamed"

    # Remove path separators and null bytes
    filename = re.sub(r"[/\\:\x00]", "_", filename)

    # Remove or replace other problematic characters
    filename = re.sub(r'[<>"|?*]', "_", filename)

    # Remove leading/trailing dots and spaces
    filename = filename.strip(". ")

    # Collapse multiple underscores
    filename = re.sub(r"_+", "_", filename)

    # Truncate if too long
    if len(filename) > max_length:
        # Preserve extension if present
        if "." in filename:
            name, ext = filename.rsplit(".", 1)
            max_name_len = max_length - len(ext) - 1
            filename = f"{name[:max_name_len]}.{ext}"
        else:
            filename = filename[:max_length]

    return filename or "unnamed"


def validate_email(email: str) -> bool:
    """Basic email validation.

    Args:
        email: Email address to validate

    Returns:
        True if email appears valid
    """
    if not email or not isinstance(email, str):
        return False

    # Basic pattern - not exhaustive but catches common issues
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email.strip()))
