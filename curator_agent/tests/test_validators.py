"""Tests for input validation utilities."""

import pytest

from curator_agent.core.exceptions import ValidationError
from curator_agent.utils.validators import (
    BLOCKED_DOMAINS,
    BLOCKED_DOMAIN_PATTERNS,
    BLOCKED_TLDS,
    URLValidationResult,
    is_safe_redirect,
    sanitize_filename,
    validate_email,
    validate_url,
    validate_url_strict,
)


class TestURLValidation:
    """Tests for URL validation."""

    def test_valid_https_url(self):
        """Valid HTTPS URL should pass."""
        result = validate_url("https://example.com/path")
        assert result.is_valid
        assert result.normalized_url == "https://example.com/path"
        assert result.error is None

    def test_valid_http_url(self):
        """Valid HTTP URL should pass."""
        result = validate_url("http://example.com")
        assert result.is_valid
        assert result.normalized_url == "http://example.com"

    def test_url_without_scheme(self):
        """URL without scheme should have https:// added."""
        result = validate_url("example.com/path")
        assert result.is_valid
        assert result.normalized_url == "https://example.com/path"

    def test_url_with_query_string(self):
        """URL with query string should be preserved."""
        result = validate_url("https://example.com/search?q=test&page=1")
        assert result.is_valid
        assert "?q=test&page=1" in result.normalized_url

    def test_trailing_slash_removed(self):
        """Trailing slashes should be removed for consistency."""
        result = validate_url("https://example.com/path/")
        assert result.is_valid
        assert result.normalized_url == "https://example.com/path"

    def test_empty_url_rejected(self):
        """Empty URL should be rejected."""
        result = validate_url("")
        assert not result.is_valid
        assert "empty" in result.error.lower()

    def test_none_url_rejected(self):
        """None URL should be rejected."""
        result = validate_url(None)
        assert not result.is_valid
        assert "empty" in result.error.lower() or "not a string" in result.error.lower()

    def test_invalid_type_rejected(self):
        """Non-string URL should be rejected."""
        result = validate_url(12345)
        assert not result.is_valid

    def test_whitespace_trimmed(self):
        """Leading/trailing whitespace should be trimmed."""
        result = validate_url("  https://example.com  ")
        assert result.is_valid
        assert result.normalized_url == "https://example.com"


class TestBlockedDomains:
    """Tests for blocked domain detection."""

    def test_localhost_blocked(self):
        """localhost should be blocked (SSRF prevention)."""
        result = validate_url("http://localhost/admin")
        assert not result.is_valid
        assert "blocked" in result.error.lower()

    def test_127_0_0_1_blocked(self):
        """127.0.0.1 should be blocked."""
        result = validate_url("http://127.0.0.1:8080/")
        assert not result.is_valid

    def test_0_0_0_0_blocked(self):
        """0.0.0.0 should be blocked."""
        result = validate_url("http://0.0.0.0/")
        assert not result.is_valid

    def test_private_ip_10_x_blocked(self):
        """10.x.x.x private IPs should be blocked."""
        result = validate_url("http://10.0.0.1/")
        assert not result.is_valid

    def test_private_ip_192_168_blocked(self):
        """192.168.x.x private IPs should be blocked."""
        result = validate_url("http://192.168.1.1/")
        assert not result.is_valid

    def test_private_ip_172_16_blocked(self):
        """172.16-31.x.x private IPs should be blocked."""
        result = validate_url("http://172.16.0.1/")
        assert not result.is_valid

        result = validate_url("http://172.31.255.255/")
        assert not result.is_valid

    def test_link_local_169_254_blocked(self):
        """169.254.x.x link-local addresses should be blocked."""
        result = validate_url("http://169.254.1.1/")
        assert not result.is_valid

    def test_gcp_metadata_blocked(self):
        """GCP metadata endpoint should be blocked."""
        result = validate_url("http://metadata.google.internal/")
        assert not result.is_valid

    def test_public_domain_allowed(self):
        """Public domains should be allowed."""
        result = validate_url("http://google.com/")
        assert result.is_valid

        result = validate_url("https://example.org/path")
        assert result.is_valid


class TestBlockedTLDs:
    """Tests for suspicious TLD blocking."""

    def test_zip_tld_blocked(self):
        """.zip TLD should be blocked (often used for phishing)."""
        result = validate_url("https://malicious.zip")
        assert not result.is_valid
        assert ".zip" in result.error

    def test_exe_tld_blocked(self):
        """.exe TLD should be blocked."""
        result = validate_url("https://download.exe")
        assert not result.is_valid

    def test_mov_tld_blocked(self):
        """.mov TLD should be blocked."""
        result = validate_url("https://video.mov")
        assert not result.is_valid

    def test_app_tld_blocked(self):
        """.app TLD should be blocked."""
        result = validate_url("https://malware.app")
        assert not result.is_valid

    def test_legitimate_tlds_allowed(self):
        """Legitimate TLDs should be allowed."""
        for tld in [".com", ".org", ".net", ".edu", ".gov", ".io", ".art"]:
            result = validate_url(f"https://example{tld}")
            assert result.is_valid, f"{tld} should be allowed"


class TestDomainFormat:
    """Tests for domain format validation."""

    def test_no_tld_rejected(self):
        """Domain without TLD should be rejected."""
        result = validate_url("https://localhost-only/")
        assert not result.is_valid
        assert "no TLD" in result.error or "invalid" in result.error.lower()

    def test_single_char_tld_rejected(self):
        """Single character TLD should be rejected."""
        result = validate_url("https://example.x/")
        assert not result.is_valid

    def test_valid_subdomain(self):
        """Valid subdomains should work."""
        result = validate_url("https://api.subdomain.example.com/")
        assert result.is_valid


class TestValidateURLStrict:
    """Tests for strict URL validation that raises exceptions."""

    def test_valid_url_returns_normalized(self):
        """Valid URL should return normalized form."""
        normalized = validate_url_strict("example.com")
        assert normalized == "https://example.com"

    def test_invalid_url_raises_validation_error(self):
        """Invalid URL should raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validate_url_strict("http://localhost/")

        assert "Invalid URL" in str(exc_info.value)
        assert exc_info.value.context["url"] == "http://localhost/"

    def test_empty_url_raises_validation_error(self):
        """Empty URL should raise ValidationError."""
        with pytest.raises(ValidationError):
            validate_url_strict("")


class TestIsSafeRedirect:
    """Tests for redirect safety checking."""

    def test_same_domain_is_safe(self):
        """Redirects to same domain should be safe."""
        assert is_safe_redirect(
            "https://example.com/page1",
            "https://example.com/page2"
        )

    def test_same_base_domain_is_safe(self):
        """Redirects to same base domain (www -> non-www) should be safe."""
        assert is_safe_redirect(
            "https://www.example.com/",
            "https://example.com/"
        )
        assert is_safe_redirect(
            "https://example.com/",
            "https://www.example.com/"
        )

    def test_subdomain_to_main_is_safe(self):
        """Redirects from subdomain to main domain should be safe."""
        assert is_safe_redirect(
            "https://api.example.com/",
            "https://www.example.com/"
        )

    def test_different_domain_with_valid_url_is_safe(self):
        """Different domain redirect is safe if the URL is valid."""
        # This allows legitimate redirects to third-party sites
        assert is_safe_redirect(
            "https://example.com/",
            "https://google.com/"
        )

    def test_redirect_to_blocked_domain_is_unsafe(self):
        """Redirects to blocked domains should be unsafe."""
        assert not is_safe_redirect(
            "https://example.com/",
            "http://localhost/"
        )
        assert not is_safe_redirect(
            "https://example.com/",
            "http://127.0.0.1/"
        )

    def test_malformed_redirect_is_unsafe(self):
        """Malformed redirect URLs should be unsafe."""
        assert not is_safe_redirect(
            "https://example.com/",
            "not-a-url"
        )


class TestSanitizeFilename:
    """Tests for filename sanitization."""

    def test_normal_filename_unchanged(self):
        """Normal filename should pass through."""
        assert sanitize_filename("document.pdf") == "document.pdf"

    def test_path_separators_replaced(self):
        """Path separators should be replaced with underscores."""
        assert "_" in sanitize_filename("path/to/file.txt")
        assert "/" not in sanitize_filename("path/to/file.txt")
        assert "\\" not in sanitize_filename("path\\to\\file.txt")

    def test_special_chars_replaced(self):
        """Special characters should be replaced."""
        result = sanitize_filename('file<with>special"chars?.txt')
        assert "<" not in result
        assert ">" not in result
        assert '"' not in result
        assert "?" not in result

    def test_leading_dots_removed(self):
        """Leading dots should be removed."""
        result = sanitize_filename("...hidden_file.txt")
        assert not result.startswith(".")

    def test_trailing_dots_removed(self):
        """Trailing dots should be removed."""
        result = sanitize_filename("file.txt...")
        assert result.endswith(".txt") or not result.endswith(".")

    def test_empty_returns_unnamed(self):
        """Empty filename should return 'unnamed'."""
        assert sanitize_filename("") == "unnamed"
        assert sanitize_filename(None) == "unnamed"

    def test_max_length_truncation(self):
        """Long filenames should be truncated."""
        long_name = "a" * 300 + ".txt"
        result = sanitize_filename(long_name, max_length=50)
        assert len(result) <= 50
        assert result.endswith(".txt")

    def test_multiple_underscores_collapsed(self):
        """Multiple consecutive underscores should be collapsed."""
        result = sanitize_filename("file___with___underscores.txt")
        assert "___" not in result

    def test_null_bytes_removed(self):
        """Null bytes should be removed."""
        result = sanitize_filename("file\x00name.txt")
        assert "\x00" not in result


class TestValidateEmail:
    """Tests for email validation."""

    def test_valid_email(self):
        """Valid email should pass."""
        assert validate_email("user@example.com")
        assert validate_email("user.name@example.co.uk")
        assert validate_email("user+tag@example.org")

    def test_invalid_email_no_at(self):
        """Email without @ should fail."""
        assert not validate_email("userexample.com")

    def test_invalid_email_no_domain(self):
        """Email without domain should fail."""
        assert not validate_email("user@")

    def test_invalid_email_no_tld(self):
        """Email without TLD should fail."""
        assert not validate_email("user@localhost")

    def test_empty_email(self):
        """Empty email should fail."""
        assert not validate_email("")
        assert not validate_email(None)

    def test_whitespace_trimmed(self):
        """Whitespace should be trimmed."""
        assert validate_email("  user@example.com  ")


class TestBlocklistsAreComplete:
    """Tests to ensure blocklists are properly defined."""

    def test_blocked_tlds_not_empty(self):
        """BLOCKED_TLDS should contain entries."""
        assert len(BLOCKED_TLDS) >= 4

    def test_blocked_domains_not_empty(self):
        """BLOCKED_DOMAINS should contain entries."""
        assert len(BLOCKED_DOMAINS) >= 3
        assert "localhost" in BLOCKED_DOMAINS

    def test_blocked_patterns_not_empty(self):
        """BLOCKED_DOMAIN_PATTERNS should contain entries."""
        assert len(BLOCKED_DOMAIN_PATTERNS) >= 3
