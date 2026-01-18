"""Performance tests for database queries."""

import time
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from curator_agent.core.models import Base, Opportunity
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.utils.hashing import generate_id, normalize_text
from curator_agent.utils.url_normalizer import normalize_url


@pytest.fixture
def perf_session():
    """Create an in-memory database for performance testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def populated_db(perf_session):
    """Populate database with 10k records."""
    opportunities = []

    for i in range(10000):
        title = f"Art Opportunity {i}"
        org = f"Organization {i % 100}"
        url = f"https://example{i}.com/opportunity/{i}"

        opp = Opportunity(
            id=generate_id(title, org, url),
            title=title,
            type="residency" if i % 3 == 0 else "grant" if i % 3 == 1 else "festival",
            org_name=org,
            source_url=url,
            normalized_title=normalize_text(title),
            normalized_url=normalize_url(url),
            relevance_score=0.5 + (i % 50) / 100,
            status="new",
        )
        opportunities.append(opp)

    # Bulk insert
    perf_session.bulk_save_objects(opportunities)
    perf_session.commit()

    return perf_session


class TestQueryPerformance:
    """Test database query performance with 10k records."""

    def test_find_duplicates_by_url_performance(self, populated_db):
        """find_duplicates() by URL should complete in <100ms with 10k records."""
        repo = OpportunityRepository(populated_db)

        # Warm up
        repo.find_duplicates("Test Title", source_url="https://warmup.com/test")

        # Time 100 queries and average
        start = time.perf_counter()
        iterations = 100

        for i in range(iterations):
            # Search for URL that exists (worst case - will find match)
            repo.find_duplicates(
                "Art Opportunity 5000",
                source_url="https://example5000.com/opportunity/5000"
            )

        elapsed = (time.perf_counter() - start) * 1000  # Convert to ms
        avg_time = elapsed / iterations

        print(f"\nfind_duplicates(URL match) avg time: {avg_time:.2f}ms")
        assert avg_time < 100, f"Query took {avg_time:.2f}ms, expected <100ms"

    def test_find_duplicates_by_title_performance(self, populated_db):
        """find_duplicates() by title should complete in <100ms with 10k records."""
        repo = OpportunityRepository(populated_db)

        # Warm up
        repo.find_duplicates("Test Title")

        # Time 100 queries and average
        start = time.perf_counter()
        iterations = 100

        for i in range(iterations):
            # Search for title that exists
            repo.find_duplicates("Art Opportunity 7500")

        elapsed = (time.perf_counter() - start) * 1000
        avg_time = elapsed / iterations

        print(f"\nfind_duplicates(title match) avg time: {avg_time:.2f}ms")
        assert avg_time < 100, f"Query took {avg_time:.2f}ms, expected <100ms"

    def test_find_duplicates_no_match_performance(self, populated_db):
        """find_duplicates() with no match should complete in <100ms."""
        repo = OpportunityRepository(populated_db)

        # Time queries for non-existent opportunities
        start = time.perf_counter()
        iterations = 100

        for i in range(iterations):
            repo.find_duplicates(
                "This Title Does Not Exist In Database",
                source_url="https://nonexistent.com/nothing"
            )

        elapsed = (time.perf_counter() - start) * 1000
        avg_time = elapsed / iterations

        print(f"\nfind_duplicates(no match) avg time: {avg_time:.2f}ms")
        assert avg_time < 100, f"Query took {avg_time:.2f}ms, expected <100ms"

    def test_get_all_with_filters_performance(self, populated_db):
        """get_all() with filters should complete in <100ms."""
        repo = OpportunityRepository(populated_db)

        start = time.perf_counter()
        iterations = 50

        for i in range(iterations):
            repo.get_all(
                types=["residency"],
                min_relevance=0.6,
                limit=100
            )

        elapsed = (time.perf_counter() - start) * 1000
        avg_time = elapsed / iterations

        print(f"\nget_all(filtered) avg time: {avg_time:.2f}ms")
        assert avg_time < 100, f"Query took {avg_time:.2f}ms, expected <100ms"

    def test_memory_usage_find_duplicates(self, populated_db):
        """find_duplicates() should not load all records into memory."""
        import tracemalloc

        repo = OpportunityRepository(populated_db)

        tracemalloc.start()

        # Run multiple queries
        for i in range(10):
            repo.find_duplicates("Test Title", source_url="https://test.com")

        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # Peak memory should be much less than loading 10k records
        # Each opportunity is ~1KB, 10k would be ~10MB
        # We expect <1MB for the queries
        peak_mb = peak / 1024 / 1024
        print(f"\nPeak memory during find_duplicates: {peak_mb:.2f}MB")

        # Allow up to 5MB (generous margin for test overhead)
        assert peak_mb < 5, f"Memory usage {peak_mb:.2f}MB suggests full table load"
