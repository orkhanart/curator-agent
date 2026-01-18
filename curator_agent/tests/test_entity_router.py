"""Tests for entity routing functionality."""

import pytest
from datetime import datetime

from curator_agent.research.entity_router import (
    EntityType,
    EntityRouter,
    RoutingResult,
    get_entity_type,
    CATEGORY_ENTITY_MAP,
    convert_to_opportunity,
    convert_to_institution,
    convert_to_event,
    convert_to_contact,
    convert_to_partnership,
)


class TestCategoryMapping:
    """Tests for category to entity type mapping."""

    def test_opportunity_categories(self):
        """Test that opportunity categories map correctly."""
        opp_categories = ["residencies", "grants", "awards", "exhibitions", "fellowships"]
        for cat in opp_categories:
            assert get_entity_type(cat) == EntityType.OPPORTUNITY

    def test_institution_categories(self):
        """Test that institution categories map correctly."""
        inst_categories = ["museums", "art-centers", "galleries", "immersive-venues"]
        for cat in inst_categories:
            assert get_entity_type(cat) == EntityType.INSTITUTION

    def test_event_categories(self):
        """Test that event categories map correctly."""
        event_categories = ["festivals", "biennales", "conferences", "fairs"]
        for cat in event_categories:
            assert get_entity_type(cat) == EntityType.EVENT

    def test_contact_categories(self):
        """Test that contact categories map correctly."""
        assert get_entity_type("curators") == EntityType.CONTACT

    def test_partnership_categories(self):
        """Test that partnership categories map correctly."""
        assert get_entity_type("tech-partnerships") == EntityType.PARTNERSHIP

    def test_unknown_category_defaults_to_opportunity(self):
        """Test that unknown categories default to opportunity."""
        assert get_entity_type("unknown-category") == EntityType.OPPORTUNITY


class TestTypeNormalization:
    """Tests for type normalization in converters."""

    def test_residencies_normalized(self):
        """Test residencies -> residency."""
        opp = convert_to_opportunity(
            {"title": "Test", "url": "http://test.com"},
            "residencies",
            "test",
        )
        assert opp.type == "residency"

    def test_grants_normalized(self):
        """Test grants -> grant."""
        opp = convert_to_opportunity(
            {"title": "Test", "url": "http://test.com"},
            "grants",
            "test",
        )
        assert opp.type == "grant"

    def test_exhibitions_normalized(self):
        """Test exhibitions -> exhibition."""
        opp = convert_to_opportunity(
            {"title": "Test", "url": "http://test.com"},
            "exhibitions",
            "test",
        )
        assert opp.type == "exhibition"

    def test_awards_normalized(self):
        """Test awards -> award."""
        opp = convert_to_opportunity(
            {"title": "Test", "url": "http://test.com"},
            "awards",
            "test",
        )
        assert opp.type == "award"

    def test_fellowships_normalized(self):
        """Test fellowships -> fellowship."""
        opp = convert_to_opportunity(
            {"title": "Test", "url": "http://test.com"},
            "fellowships",
            "test",
        )
        assert opp.type == "fellowship"


class TestOpportunityConverter:
    """Tests for opportunity converter."""

    def test_basic_conversion(self):
        """Test basic opportunity conversion."""
        data = {
            "title": "Test Residency",
            "organization": "Art Center",
            "location": "Berlin, Germany",
            "url": "http://test.com",
            "deadline": "April 1, 2026",
            "relevance": "high",
        }
        opp = convert_to_opportunity(data, "residencies", "test")

        assert opp.title == "Test Residency"
        assert opp.org_name == "Art Center"
        assert opp.org_location == "Berlin, Germany"
        assert opp.org_country == "Germany"
        assert opp.source_url == "http://test.com"
        assert opp.relevance_score == 0.85  # high

    def test_organization_dict(self):
        """Test organization as dict."""
        data = {
            "title": "Test",
            "organization": {"name": "Org Name", "url": "http://org.com"},
            "url": "http://test.com",
        }
        opp = convert_to_opportunity(data, "residencies", "test")
        assert opp.org_name == "Org Name"

    def test_relevance_mapping(self):
        """Test relevance string to score mapping."""
        for rel, expected in [("high", 0.85), ("medium", 0.55), ("low", 0.25)]:
            opp = convert_to_opportunity(
                {"title": "Test", "url": "http://test.com", "relevance": rel},
                "residencies",
                "test",
            )
            assert opp.relevance_score == expected


class TestInstitutionConverter:
    """Tests for institution converter."""

    def test_museum_conversion(self):
        """Test museum conversion."""
        data = {
            "title": "Modern Museum",
            "location": "Vienna, Austria",
            "url": "http://museum.at",
            "relevance": "high",
        }
        inst = convert_to_institution(data, "museums", "test")

        assert inst.name == "Modern Museum"
        assert inst.type == "museum"
        assert inst.city == "Vienna"
        assert inst.country == "Austria"
        assert inst.website == "http://museum.at"

    def test_gallery_conversion(self):
        """Test gallery conversion."""
        data = {"title": "Cool Gallery", "location": "Paris, France"}
        inst = convert_to_institution(data, "galleries", "test")
        assert inst.type == "gallery"

    def test_art_center_conversion(self):
        """Test art center conversion."""
        data = {"title": "Digital Arts Center", "location": "Amsterdam, Netherlands"}
        inst = convert_to_institution(data, "art-centers", "test")
        assert inst.type == "art_center"

    def test_immersive_venue_conversion(self):
        """Test immersive venue conversion."""
        data = {
            "title": "Atelier des Lumières",
            "location": "Paris, France",
            "url": "https://www.atelier-lumieres.com",
            "description": "Digital immersive art experience venue",
            "relevance": "high",
        }
        inst = convert_to_institution(data, "immersive-venues", "test")
        assert inst.name == "Atelier des Lumières"
        assert inst.type == "immersive_venue"
        assert inst.city == "Paris"
        assert inst.country == "France"
        assert inst.relevance_score == 0.85


class TestEventConverter:
    """Tests for event converter."""

    def test_festival_conversion(self):
        """Test festival conversion."""
        data = {
            "title": "Digital Festival",
            "location": "Amsterdam, Netherlands",
            "url": "http://fest.nl",
            "description": "Annual digital arts festival",
        }
        event = convert_to_event(data, "festivals", "test")

        assert event.name == "Digital Festival"
        assert event.type == "festival"
        assert event.city == "Amsterdam"
        assert event.country == "Netherlands"
        assert event.is_recurring is True  # "Annual" detected

    def test_biennale_conversion(self):
        """Test biennale conversion."""
        data = {"title": "Venice Biennale", "location": "Venice, Italy"}
        event = convert_to_event(data, "biennales", "test")
        assert event.type == "biennale"

    def test_recurring_detection(self):
        """Test recurring event detection."""
        # Should detect "annual"
        event = convert_to_event(
            {"title": "Annual Show", "location": "Berlin"},
            "festivals",
            "test",
        )
        assert event.is_recurring is True

        # Should detect "edition" pattern
        event = convert_to_event(
            {"title": "15th Edition Festival", "location": "Paris"},
            "festivals",
            "test",
        )
        assert event.is_recurring is True

    def test_open_call_detection(self):
        """Test open call detection."""
        event = convert_to_event(
            {
                "title": "Art Festival",
                "location": "Berlin",
                "description": "Open call for submissions",
            },
            "festivals",
            "test",
        )
        assert event.has_open_call is True


class TestContactConverter:
    """Tests for contact converter."""

    def test_curator_conversion(self):
        """Test curator conversion."""
        data = {
            "title": "Jane Curator",
            "organization": "MoMA",
            "location": "New York",
            "relevance": "high",
        }
        contact = convert_to_contact(data, "curators", "test")

        assert contact.name == "Jane Curator"
        assert contact.role == "curator"
        assert contact.organization_name == "MoMA"
        assert contact.location == "New York"


class TestPartnershipConverter:
    """Tests for partnership converter."""

    def test_tech_partnership_conversion(self):
        """Test tech partnership conversion."""
        data = {
            "title": "AI Art Residency",
            "organization": "Google Arts",
            "url": "http://google.com/arts",
            "deadline": "May 2026",
            "relevance": "high",
        }
        partner = convert_to_partnership(data, "tech-partnerships", "test")

        assert partner.name == "AI Art Residency"
        assert partner.organization == "Google Arts"
        assert partner.type == "tech_residency"
        assert partner.website == "http://google.com/arts"
