"""Tests for date parsing utilities with validation."""

from datetime import date, datetime, timedelta

import pytest

from curator_agent.utils.date_parser import (
    DURATION_PATTERNS,
    MAX_VALID_YEAR,
    MIN_VALID_YEAR,
    ROLLING_KEYWORDS,
    _looks_like_duration,
    days_until,
    format_date,
    format_relative_date,
    get_deadline_urgency,
    is_rolling,
    parse_deadline,
    validate_parsed_date,
)


class TestParseDeadlineFormats:
    """Tests for various date format parsing."""

    def test_iso_format(self):
        """ISO format YYYY-MM-DD should parse correctly."""
        result = parse_deadline("2026-03-15")
        assert result == date(2026, 3, 15)

    def test_american_format(self):
        """American format MM/DD/YYYY should parse."""
        result = parse_deadline("03/15/2026")
        assert result == date(2026, 3, 15)

    def test_month_day_year_long(self):
        """Month DD, YYYY format should parse."""
        result = parse_deadline("January 15, 2026")
        assert result == date(2026, 1, 15)

    def test_month_day_year_short(self):
        """Mon DD, YYYY format should parse."""
        result = parse_deadline("Jan 15, 2026")
        assert result == date(2026, 1, 15)

    def test_day_month_year(self):
        """DD Month YYYY format should parse."""
        result = parse_deadline("15 January 2026")
        assert result == date(2026, 1, 15)

    def test_month_day_without_year(self):
        """Month DD without year should assume current/next year."""
        result = parse_deadline("January 15")
        assert result is not None
        assert result.month == 1
        assert result.day == 15

    def test_empty_string(self):
        """Empty string should return None."""
        assert parse_deadline("") is None
        assert parse_deadline(None) is None

    def test_whitespace_trimmed(self):
        """Whitespace should be trimmed."""
        result = parse_deadline("  2026-03-15  ")
        assert result == date(2026, 3, 15)


class TestRollingDeadlines:
    """Tests for rolling/ongoing deadline detection."""

    def test_rolling_keyword(self):
        """'rolling' should return None."""
        assert parse_deadline("rolling") is None
        assert parse_deadline("Rolling deadline") is None

    def test_ongoing_keyword(self):
        """'ongoing' should return None."""
        assert parse_deadline("Ongoing") is None

    def test_open_keyword(self):
        """'open' should return None."""
        assert parse_deadline("Open call") is None

    def test_tbd_keyword(self):
        """'TBD' should return None."""
        assert parse_deadline("TBD") is None

    def test_continuous_keyword(self):
        """'continuous' should return None."""
        assert parse_deadline("Continuous intake") is None

    def test_year_round_keyword(self):
        """'year-round' should return None."""
        assert parse_deadline("Year-round applications") is None

    def test_no_deadline_keyword(self):
        """'no deadline' should return None."""
        assert parse_deadline("No deadline") is None

    def test_is_rolling_function(self):
        """is_rolling() should detect rolling deadlines."""
        assert is_rolling("Rolling basis")
        assert is_rolling("ongoing")
        assert is_rolling("Open applications")
        assert not is_rolling("March 15, 2026")
        assert not is_rolling("")
        assert not is_rolling(None)


class TestDurationDetection:
    """Tests for duration string detection (preventing misparse)."""

    def test_days_range_detected(self):
        """'2-3 days' should be detected as duration."""
        assert _looks_like_duration("2-3 days")
        assert _looks_like_duration("10-14 days")

    def test_weeks_range_detected(self):
        """'2-3 weeks' should be detected as duration."""
        assert _looks_like_duration("2-3 weeks")

    def test_months_range_detected(self):
        """'2-3 months' should be detected as duration."""
        assert _looks_like_duration("2-3 months")

    def test_a_few_days_detected(self):
        """'a few days' should be detected as duration."""
        assert _looks_like_duration("a few days")
        assert _looks_like_duration("A few weeks")

    def test_several_weeks_detected(self):
        """'several weeks' should be detected as duration."""
        assert _looks_like_duration("several weeks")

    def test_within_days_detected(self):
        """'within 3 days' should be detected as duration."""
        assert _looks_like_duration("within 3 days")
        assert _looks_like_duration("Within 2 weeks")

    def test_about_days_detected(self):
        """'about 5 days' should be detected as duration."""
        assert _looks_like_duration("about 5 days")
        assert _looks_like_duration("approximately 2 months")

    def test_actual_date_not_duration(self):
        """Actual dates should not be detected as durations."""
        assert not _looks_like_duration("March 15, 2026")
        assert not _looks_like_duration("2026-03-15")
        assert not _looks_like_duration("15 January 2026")

    def test_empty_not_duration(self):
        """Empty string should not be detected as duration."""
        assert not _looks_like_duration("")
        assert not _looks_like_duration(None)

    def test_duration_not_parsed_as_date(self):
        """Duration strings should not be misinterpreted as dates."""
        # "2-3 days" should NOT be parsed as February 3rd
        assert parse_deadline("2-3 days") is None
        assert parse_deadline("within 5 days") is None
        assert parse_deadline("a few weeks") is None


class TestDateValidation:
    """Tests for date bounds validation."""

    def test_current_year_valid(self):
        """Current year dates should be valid."""
        today = date.today()
        is_valid, error = validate_parsed_date(today)
        assert is_valid
        assert error is None

    def test_next_year_valid(self):
        """Next year dates should be valid."""
        next_year = date.today().replace(year=date.today().year + 1)
        is_valid, error = validate_parsed_date(next_year)
        assert is_valid

    def test_far_future_invalid(self):
        """Dates too far in the future should be invalid."""
        far_future = date.today().replace(year=date.today().year + 10)
        is_valid, error = validate_parsed_date(far_future)
        assert not is_valid
        assert "too far in the future" in error

    def test_far_past_invalid(self):
        """Dates too far in the past should be invalid."""
        far_past = date.today().replace(year=date.today().year - 5)
        is_valid, error = validate_parsed_date(far_past)
        assert not is_valid
        assert "too far in the past" in error

    def test_datetime_converted_to_date(self):
        """datetime objects should be converted to date for validation."""
        dt = datetime.now()
        is_valid, error = validate_parsed_date(dt)
        assert is_valid

    def test_context_in_error_message(self):
        """Context should appear in error messages."""
        far_future = date.today().replace(year=date.today().year + 10)
        is_valid, error = validate_parsed_date(far_future, context="submission")
        assert "submission" in error

    def test_min_max_year_bounds(self):
        """MIN_VALID_YEAR and MAX_VALID_YEAR should be reasonable."""
        current_year = datetime.now().year
        assert MIN_VALID_YEAR >= current_year - 2  # At most 2 years ago
        assert MAX_VALID_YEAR <= current_year + 10  # At most 10 years ahead


class TestDaysUntil:
    """Tests for days_until calculation."""

    def test_future_date_positive(self):
        """Future dates should return positive days."""
        future = date.today() + timedelta(days=10)
        assert days_until(future) == 10

    def test_past_date_negative(self):
        """Past dates should return negative days."""
        past = date.today() - timedelta(days=5)
        assert days_until(past) == -5

    def test_today_zero(self):
        """Today should return 0."""
        assert days_until(date.today()) == 0

    def test_string_date(self):
        """String dates should be parsed."""
        future = date.today() + timedelta(days=30)
        future_str = future.strftime("%Y-%m-%d")
        result = days_until(future_str)
        assert result == 30

    def test_datetime_input(self):
        """datetime objects should work."""
        future_dt = datetime.now() + timedelta(days=7)
        result = days_until(future_dt)
        assert result == 7

    def test_none_returns_none(self):
        """None input should return None."""
        assert days_until(None) is None

    def test_invalid_string_returns_none(self):
        """Invalid string should return None."""
        assert days_until("not a date") is None


class TestGetDeadlineUrgency:
    """Tests for deadline urgency categorization."""

    def test_critical_0_to_7_days(self):
        """0-7 days should be CRITICAL."""
        assert get_deadline_urgency(date.today()) == "CRITICAL"
        assert get_deadline_urgency(date.today() + timedelta(days=7)) == "CRITICAL"

    def test_urgent_8_to_14_days(self):
        """8-14 days should be URGENT."""
        assert get_deadline_urgency(date.today() + timedelta(days=8)) == "URGENT"
        assert get_deadline_urgency(date.today() + timedelta(days=14)) == "URGENT"

    def test_upcoming_15_to_30_days(self):
        """15-30 days should be UPCOMING."""
        assert get_deadline_urgency(date.today() + timedelta(days=15)) == "UPCOMING"
        assert get_deadline_urgency(date.today() + timedelta(days=30)) == "UPCOMING"

    def test_tracked_31_to_90_days(self):
        """31-90 days should be TRACKED."""
        assert get_deadline_urgency(date.today() + timedelta(days=31)) == "TRACKED"
        assert get_deadline_urgency(date.today() + timedelta(days=90)) == "TRACKED"

    def test_future_over_90_days(self):
        """Over 90 days should be FUTURE."""
        assert get_deadline_urgency(date.today() + timedelta(days=91)) == "FUTURE"
        assert get_deadline_urgency(date.today() + timedelta(days=365)) == "FUTURE"

    def test_passed_negative_days(self):
        """Past dates should be PASSED."""
        assert get_deadline_urgency(date.today() - timedelta(days=1)) == "PASSED"

    def test_none_returns_none(self):
        """None should return NONE."""
        assert get_deadline_urgency(None) == "NONE"

    def test_string_date(self):
        """String dates should work."""
        future = date.today() + timedelta(days=5)
        assert get_deadline_urgency(future.strftime("%Y-%m-%d")) == "CRITICAL"


class TestFormatDate:
    """Tests for date formatting."""

    def test_default_format(self):
        """Default format should be YYYY-MM-DD."""
        result = format_date(date(2026, 3, 15))
        assert result == "2026-03-15"

    def test_custom_format(self):
        """Custom format should be applied."""
        result = format_date(date(2026, 3, 15), fmt="%B %d, %Y")
        assert result == "March 15, 2026"

    def test_datetime_input(self):
        """datetime should be converted to date."""
        result = format_date(datetime(2026, 3, 15, 10, 30))
        assert result == "2026-03-15"

    def test_none_returns_none(self):
        """None input should return None."""
        assert format_date(None) is None


class TestFormatRelativeDate:
    """Tests for relative date formatting."""

    def test_today(self):
        """Today should return 'Today'."""
        assert format_relative_date(date.today()) == "Today"

    def test_tomorrow(self):
        """Tomorrow should return 'Tomorrow'."""
        assert format_relative_date(date.today() + timedelta(days=1)) == "Tomorrow"

    def test_yesterday(self):
        """Yesterday should return 'Yesterday'."""
        assert format_relative_date(date.today() - timedelta(days=1)) == "Yesterday"

    def test_days_ahead(self):
        """Days ahead should be 'In X days'."""
        result = format_relative_date(date.today() + timedelta(days=3))
        assert "3 days" in result

    def test_weeks_ahead(self):
        """Weeks ahead should be 'In X weeks'."""
        result = format_relative_date(date.today() + timedelta(days=14))
        assert "2 week" in result

    def test_days_ago(self):
        """Days ago should be 'X days ago'."""
        result = format_relative_date(date.today() - timedelta(days=3))
        assert "3 days ago" in result

    def test_none_returns_no_deadline(self):
        """None should return 'No deadline'."""
        assert format_relative_date(None) == "No deadline"


class TestRollingKeywords:
    """Tests for rolling keywords configuration."""

    def test_rolling_keywords_not_empty(self):
        """ROLLING_KEYWORDS should be populated."""
        assert len(ROLLING_KEYWORDS) >= 5

    def test_common_keywords_present(self):
        """Common rolling keywords should be present."""
        assert "rolling" in ROLLING_KEYWORDS
        assert "ongoing" in ROLLING_KEYWORDS
        assert "open" in ROLLING_KEYWORDS


class TestDurationPatterns:
    """Tests for duration pattern configuration."""

    def test_duration_patterns_not_empty(self):
        """DURATION_PATTERNS should be populated."""
        assert len(DURATION_PATTERNS) >= 2

    def test_patterns_are_valid_regex(self):
        """All duration patterns should be valid regex."""
        import re

        for pattern in DURATION_PATTERNS:
            # Should not raise
            re.compile(pattern, re.IGNORECASE)
