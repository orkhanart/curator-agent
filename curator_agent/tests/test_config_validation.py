"""Tests for configuration validation."""

import pytest
from pydantic import ValidationError

from curator_agent.config import ResearchConfig


class TestResearchConfigConcurrentRequests:
    """Tests for max_concurrent_requests validation."""

    def test_valid_concurrent_requests(self):
        """Valid concurrent requests values should work."""
        config = ResearchConfig(max_concurrent_requests=5)
        assert config.max_concurrent_requests == 5

    def test_min_concurrent_requests(self):
        """Minimum value of 1 should work."""
        config = ResearchConfig(max_concurrent_requests=1)
        assert config.max_concurrent_requests == 1

    def test_max_concurrent_requests(self):
        """Maximum value of 20 should work."""
        config = ResearchConfig(max_concurrent_requests=20)
        assert config.max_concurrent_requests == 20

    def test_zero_concurrent_requests_rejected(self):
        """Zero should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(max_concurrent_requests=0)
        assert "between 1 and 20" in str(exc_info.value)

    def test_negative_concurrent_requests_rejected(self):
        """Negative values should be rejected."""
        with pytest.raises(ValidationError):
            ResearchConfig(max_concurrent_requests=-5)

    def test_over_max_concurrent_requests_rejected(self):
        """Values over 20 should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(max_concurrent_requests=25)
        assert "between 1 and 20" in str(exc_info.value)


class TestResearchConfigRequestsPerMinute:
    """Tests for requests_per_minute validation."""

    def test_valid_requests_per_minute(self):
        """Valid rate limit values should work."""
        config = ResearchConfig(requests_per_minute=30)
        assert config.requests_per_minute == 30

    def test_min_requests_per_minute(self):
        """Minimum value of 1 should work."""
        config = ResearchConfig(requests_per_minute=1)
        assert config.requests_per_minute == 1

    def test_max_requests_per_minute(self):
        """Maximum value of 120 should work."""
        config = ResearchConfig(requests_per_minute=120)
        assert config.requests_per_minute == 120

    def test_zero_requests_per_minute_rejected(self):
        """Zero should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(requests_per_minute=0)
        assert "between 1 and 120" in str(exc_info.value)

    def test_negative_requests_per_minute_rejected(self):
        """Negative values should be rejected."""
        with pytest.raises(ValidationError):
            ResearchConfig(requests_per_minute=-10)

    def test_over_max_requests_per_minute_rejected(self):
        """Values over 120 should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(requests_per_minute=200)
        assert "between 1 and 120" in str(exc_info.value)


class TestResearchConfigTimeout:
    """Tests for request_timeout validation."""

    def test_valid_timeout(self):
        """Valid timeout values should work."""
        config = ResearchConfig(request_timeout=30)
        assert config.request_timeout == 30

    def test_min_timeout(self):
        """Minimum value of 5 should work."""
        config = ResearchConfig(request_timeout=5)
        assert config.request_timeout == 5

    def test_max_timeout(self):
        """Maximum value of 120 should work."""
        config = ResearchConfig(request_timeout=120)
        assert config.request_timeout == 120

    def test_below_min_timeout_rejected(self):
        """Values below 5 should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(request_timeout=2)
        assert "between 5 and 120" in str(exc_info.value)

    def test_zero_timeout_rejected(self):
        """Zero should be rejected."""
        with pytest.raises(ValidationError):
            ResearchConfig(request_timeout=0)

    def test_over_max_timeout_rejected(self):
        """Values over 120 should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(request_timeout=300)
        assert "between 5 and 120" in str(exc_info.value)


class TestResearchConfigRelevanceThresholds:
    """Tests for relevance threshold validation."""

    def test_valid_high_relevance(self):
        """Valid high_relevance_min should work."""
        config = ResearchConfig(high_relevance_min=0.7)
        assert config.high_relevance_min == 0.7

    def test_valid_medium_relevance(self):
        """Valid medium_relevance_min should work."""
        config = ResearchConfig(medium_relevance_min=0.4)
        assert config.medium_relevance_min == 0.4

    def test_zero_relevance_valid(self):
        """Zero is a valid threshold (matches nothing)."""
        config = ResearchConfig(high_relevance_min=0.0)
        assert config.high_relevance_min == 0.0

    def test_one_relevance_valid(self):
        """1.0 is a valid threshold (exact match only)."""
        config = ResearchConfig(high_relevance_min=1.0)
        assert config.high_relevance_min == 1.0

    def test_negative_relevance_rejected(self):
        """Negative values should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(high_relevance_min=-0.1)
        assert "between 0.0 and 1.0" in str(exc_info.value)

    def test_over_one_relevance_rejected(self):
        """Values over 1.0 should be rejected."""
        with pytest.raises(ValidationError) as exc_info:
            ResearchConfig(medium_relevance_min=1.5)
        assert "between 0.0 and 1.0" in str(exc_info.value)


class TestResearchConfigDefaults:
    """Tests for default configuration values."""

    def test_default_values(self):
        """Default values should be reasonable."""
        config = ResearchConfig()

        # Check defaults exist and are valid
        assert config.high_relevance_min == 0.7
        assert config.medium_relevance_min == 0.4
        assert config.request_timeout == 30
        assert config.max_concurrent_requests == 5
        assert config.requests_per_minute == 30
        assert "CuratorAgent" in config.user_agent

    def test_defaults_within_bounds(self):
        """Default values should be within validation bounds."""
        config = ResearchConfig()

        # All defaults should pass validation
        assert 1 <= config.max_concurrent_requests <= 20
        assert 1 <= config.requests_per_minute <= 120
        assert 5 <= config.request_timeout <= 120
        assert 0.0 <= config.high_relevance_min <= 1.0
        assert 0.0 <= config.medium_relevance_min <= 1.0


class TestResearchConfigCombinations:
    """Tests for combined configuration scenarios."""

    def test_all_min_values(self):
        """All minimum values should work together."""
        config = ResearchConfig(
            max_concurrent_requests=1,
            requests_per_minute=1,
            request_timeout=5,
            high_relevance_min=0.0,
            medium_relevance_min=0.0,
        )
        assert config.max_concurrent_requests == 1

    def test_all_max_values(self):
        """All maximum values should work together."""
        config = ResearchConfig(
            max_concurrent_requests=20,
            requests_per_minute=120,
            request_timeout=120,
            high_relevance_min=1.0,
            medium_relevance_min=1.0,
        )
        assert config.requests_per_minute == 120

    def test_typical_production_values(self):
        """Typical production values should work."""
        config = ResearchConfig(
            max_concurrent_requests=10,
            requests_per_minute=60,
            request_timeout=45,
            high_relevance_min=0.75,
            medium_relevance_min=0.5,
        )
        assert config.max_concurrent_requests == 10
        assert config.requests_per_minute == 60


class TestResearchConfigEdgeCases:
    """Tests for edge cases in configuration."""

    def test_boundary_concurrent_requests_lower(self):
        """Boundary value 1 should work."""
        config = ResearchConfig(max_concurrent_requests=1)
        assert config.max_concurrent_requests == 1

    def test_boundary_concurrent_requests_upper(self):
        """Boundary value 20 should work."""
        config = ResearchConfig(max_concurrent_requests=20)
        assert config.max_concurrent_requests == 20

    def test_just_outside_boundary_lower(self):
        """Just below boundary should fail."""
        with pytest.raises(ValidationError):
            ResearchConfig(max_concurrent_requests=0)

    def test_just_outside_boundary_upper(self):
        """Just above boundary should fail."""
        with pytest.raises(ValidationError):
            ResearchConfig(max_concurrent_requests=21)

    def test_float_relevance_precision(self):
        """Float values should maintain precision."""
        config = ResearchConfig(
            high_relevance_min=0.75,
            medium_relevance_min=0.333,
        )
        assert config.high_relevance_min == 0.75
        assert abs(config.medium_relevance_min - 0.333) < 0.001
