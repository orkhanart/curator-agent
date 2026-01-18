"""Research engine orchestrator.

Coordinates web scraping, Claude discovery, and opportunity processing.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Optional

import httpx
from sqlalchemy.orm import Session

from curator_agent.config import get_config
from curator_agent.core.data_validator import validate_opportunity, is_valid_title
from curator_agent.core.exceptions import (
    ConfigurationError,
    ResearchError,
    ScrapingError,
    ValidationError,
)


logger = logging.getLogger(__name__)
from curator_agent.core.database import session_scope
from curator_agent.core.models import Opportunity, ResearchSession, Source
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.sources import SourceRepository
from curator_agent.core.services.deduplication import DeduplicationService
from curator_agent.core.services.relevance import RelevanceEngine
from curator_agent.research.claude_discovery import ClaudeDiscovery, DiscoveredOpportunity
from curator_agent.research.entity_router import EntityRouter, EntityType, get_entity_type
from curator_agent.research.query_generator import QueryGenerator
from curator_agent.research.scraper import WebScraper, OpportunityExtractor
from curator_agent.research.verifier import URLVerifier, VerificationResult
from curator_agent.utils.rate_limiter import RateLimiter
from curator_agent.utils.validators import validate_url


@dataclass
class ResearchResult:
    """Result of a research session."""

    category: str
    entity_type: str = ""  # Track which entity type was researched
    found: int = 0
    verified: int = 0
    added: int = 0
    duplicates: int = 0
    rejected: int = 0  # Junk data filtered out
    errors: int = 0
    sources_checked: int = 0
    entities: list = field(default_factory=list)  # Raw discovered items
    started_at: datetime = None
    completed_at: datetime = None

    def __post_init__(self):
        if self.started_at is None:
            self.started_at = datetime.now()
        if not self.entity_type:
            self.entity_type = get_entity_type(self.category).value

    # Backward compatibility alias
    @property
    def opportunities(self) -> list:
        """Alias for entities (backward compatibility)."""
        return self.entities

    @opportunities.setter
    def opportunities(self, value: list) -> None:
        """Alias for entities (backward compatibility)."""
        self.entities = value

    def complete(self):
        """Mark research as complete."""
        self.completed_at = datetime.now()

    @property
    def duration_seconds(self) -> float:
        """Get duration in seconds."""
        if not self.completed_at:
            return 0
        return (self.completed_at - self.started_at).total_seconds()


class ResearchEngine:
    """Orchestrates research across multiple sources and methods."""

    def __init__(self, session: Session):
        self.session = session
        self.config = get_config()

        # Initialize components
        self.query_generator = QueryGenerator()
        self.scraper = WebScraper()
        self.extractor = OpportunityExtractor()
        self.verifier = URLVerifier()
        self.relevance_engine = RelevanceEngine()

        # Rate limiter - enforces requests_per_minute from config
        self.rate_limiter = RateLimiter(self.config.research.requests_per_minute)

        # Repositories
        self.opp_repo = OpportunityRepository(session)
        self.source_repo = SourceRepository(session)

        # Entity router - routes research results to correct entity tables
        self.entity_router = EntityRouter(session)

        # Services
        self.dedup_service = DeduplicationService(session)

        # Progress callback
        self._progress_callback: Optional[Callable[[str, int, int], None]] = None

    def set_progress_callback(
        self, callback: Callable[[str, int, int], None]
    ) -> None:
        """Set callback for progress updates.

        Args:
            callback: Function(message, current, total)
        """
        self._progress_callback = callback

    def _report_progress(self, message: str, current: int = 0, total: int = 0) -> None:
        """Report progress if callback is set."""
        if self._progress_callback:
            self._progress_callback(message, current, total)

    async def research_category(
        self,
        category: str,
        use_claude: bool = True,
        use_scraping: bool = True,
        query_count: int = 5,
        month_filter: str = "all",
        region_filter: str = "all",
    ) -> ResearchResult:
        """Research a single category.

        Args:
            category: Category to research (residencies, grants, etc.)
            use_claude: Whether to use Claude API for discovery
            use_scraping: Whether to scrape verified sources
            query_count: Number of queries to generate
            month_filter: Filter to specific month ("all" for any timing)
            region_filter: Filter to specific region ("all" for any region)

        Returns:
            ResearchResult with statistics
        """
        result = ResearchResult(category=category)
        logger.info("Starting research for category: %s", category)
        if month_filter != "all":
            logger.info("  Month filter: %s", month_filter)
        if region_filter != "all":
            logger.info("  Region filter: %s", region_filter)
        self._report_progress(f"Starting research: {category}", 0, 100)

        try:
            # Generate queries - pass session to avoid lock contention
            queries = self.query_generator.generate_for_category(
                category, count=query_count, session=self.session,
                month_filter=month_filter, region_filter=region_filter
            )
            logger.info("Generated %d search queries", len(queries))
            for i, q in enumerate(queries, 1):
                logger.debug("  Query %d: %s", i, q[:80])
            self._report_progress(f"Generated {len(queries)} queries", 10, 100)

            # Claude discovery
            if use_claude:
                self._report_progress("Running Claude discovery...", 20, 100)
                await self._run_claude_discovery(result, queries)

            # Source scraping
            if use_scraping:
                self._report_progress("Scraping verified sources...", 50, 100)
                await self._run_source_scraping(result, category)

            # Verify and deduplicate
            self._report_progress("Verifying and deduplicating...", 80, 100)
            await self._verify_and_add(result)

            result.complete()
            self._report_progress(
                f"Complete: {result.added} added, {result.duplicates} duplicates, {result.rejected} rejected",
                100,
                100,
            )

            # Save research session
            self._save_session(result)

        except (httpx.HTTPError, ResearchError) as e:
            result.errors += 1
            logger.error("Research error for category %s: %s", category, e)
            self._report_progress(f"Error: {str(e)}", 100, 100)
            raise ResearchError(
                f"Research failed for category '{category}'",
                category=category,
                recovery_hint="Check network connection and retry",
            ) from e

        return result

    async def _run_claude_discovery(
        self, result: ResearchResult, queries: list[str]
    ) -> None:
        """Run Claude-based discovery."""
        logger.info("Starting Claude API discovery with %d queries", len(queries))
        try:
            discovery = ClaudeDiscovery()

            for i, query in enumerate(queries):
                logger.info("Claude query %d/%d: %s", i + 1, len(queries), query[:60])
                self._report_progress(
                    f"Query {i + 1}/{len(queries)}: {query[:50]}...",
                    20 + int(30 * i / len(queries)),
                    100,
                )

                try:
                    opportunities = discovery.discover(query, result.category)
                    result.found += len(opportunities)
                    logger.info("  Found %d opportunities", len(opportunities))

                    for opp in opportunities:
                        result.opportunities.append(opp.to_dict())
                        logger.debug("    - %s", opp.title[:50] if opp.title else "Untitled")

                except (httpx.HTTPError, ResearchError) as e:
                    logger.warning("Claude discovery failed for query '%s': %s", query[:50], e)
                    result.errors += 1
                    continue

                # Rate limiting - uses configured requests_per_minute
                await self.rate_limiter.acquire()

        except (ValueError, ConfigurationError):
            # Claude API not configured, skip
            logger.warning("Claude API not configured, skipping discovery")
            pass

    async def _run_source_scraping(
        self, result: ResearchResult, category: str
    ) -> None:
        """Scrape verified sources for opportunities."""
        # Get sources for this category
        sources = self.source_repo.get_all(category=category, verified_only=True)
        if not sources:
            # Get all sources if none match category
            sources = self.source_repo.get_all(verified_only=True)

        result.sources_checked = len(sources)
        logger.info("Starting web scraping with %d verified sources", min(len(sources), 10))

        for i, source in enumerate(sources[:10]):  # Limit to 10 sources
            logger.info("Scraping %d/%d: %s", i + 1, min(len(sources), 10), source.name)
            self._report_progress(
                f"Scraping: {source.name}",
                50 + int(30 * i / min(len(sources), 10)),
                100,
            )

            try:
                page = await self.scraper.fetch_page(source.url)
                if page.error:
                    logger.warning("  Page error: %s", page.error)
                    continue

                extracted = self.extractor.extract_from_page(page, source.url)
                result.found += len(extracted)
                logger.info("  Extracted %d opportunities", len(extracted))

                for opp in extracted:
                    result.opportunities.append({
                        "title": opp.title,
                        "url": opp.url,
                        "organization": opp.organization or source.name,
                        "deadline": opp.deadline,
                        "location": None,
                    })

            except (httpx.HTTPError, ScrapingError, OSError) as e:
                logger.warning("Failed to scrape source %s: %s", source.name, e)
                result.errors += 1
                continue

            # Rate limiting - uses configured requests_per_minute
            await self.rate_limiter.acquire()

    async def _verify_and_add(self, result: ResearchResult) -> None:
        """Verify URLs and add non-duplicate entities.

        Routes research results to the appropriate entity table based on category:
        - residencies, grants, awards, exhibitions → Opportunity
        - museums, galleries, art-centers → Institution
        - festivals, biennales, conferences, fairs → Event
        - curators → Contact
        - tech-partnerships → Partnership
        """
        entity_type = get_entity_type(result.category)
        logger.info("Verifying and deduplicating %d items", len(result.entities))

        # Build dedup index (currently only for opportunities)
        # TODO: Add entity-specific deduplication for other types
        if entity_type == EntityType.OPPORTUNITY:
            self.dedup_service.build_index()

        for idx, item_data in enumerate(result.entities):
            title = item_data.get("title", "Untitled")[:40]

            # First, validate data quality (filter junk scraped data)
            is_valid, issues = validate_opportunity(item_data)
            if not is_valid:
                logger.debug("  [%d] Rejected (junk data): %s - %s", idx + 1, title, issues[0] if issues else "unknown")
                result.rejected += 1
                continue

            # Check for duplicates (currently only for opportunities)
            if entity_type == EntityType.OPPORTUNITY:
                dup_result = self.dedup_service.check_duplicate(
                    title=item_data.get("title", ""),
                    org_name=item_data.get("organization"),
                    source_url=item_data.get("url"),
                )

                if dup_result.is_duplicate:
                    logger.debug("  [%d] Duplicate: %s", idx + 1, title)
                    result.duplicates += 1
                    continue

            # Validate and verify URL
            url = item_data.get("url", "")
            if url:
                # First, validate URL structure and check for SSRF
                url_validation = validate_url(url)
                if not url_validation.is_valid:
                    logger.debug("  [%d] Invalid URL: %s", idx + 1, url[:50])
                    continue

                # Then verify the URL is reachable
                logger.debug("  [%d] Verifying URL: %s", idx + 1, url[:60])
                verification = await self.verifier.verify_url(url)
                if not verification.is_valid:
                    logger.debug("  [%d] URL unreachable: %s", idx + 1, title)
                    continue
                result.verified += 1

            # Route to correct entity table
            try:
                routing_result = self.entity_router.route_and_save(
                    item_data,
                    result.category,
                    discovered_by="research_engine",
                )

                # Score relevance for opportunities
                if routing_result.entity_type == EntityType.OPPORTUNITY:
                    self.relevance_engine.update_opportunity_relevance(routing_result.entity)
                    self.dedup_service.add_to_index(routing_result.entity)

                logger.info("  [%d] Added: %s", idx + 1, title)
                result.added += 1

            except (ValidationError, ValueError, KeyError) as e:
                logger.warning(
                    "Failed to convert %s '%s': %s",
                    entity_type.value,
                    item_data.get("title", "unknown"),
                    e,
                )
                result.errors += 1

        logger.info("Verification complete: %d verified, %d added, %d duplicates, %d rejected",
                   result.verified, result.added, result.duplicates, result.rejected)
        self.session.flush()

    def _save_session(self, result: ResearchResult) -> None:
        """Save research session to database."""
        session_record = ResearchSession(
            category=result.category,
            started_at=result.started_at,
            completed_at=result.completed_at,
            status="completed" if result.errors == 0 else "completed_with_errors",
            found=result.found,
            verified=result.verified,
            added=result.added,
            duplicates=result.duplicates,
        )
        self.session.add(session_record)
        self.session.flush()

    def research_category_sync(
        self,
        category: str,
        use_claude: bool = True,
        use_scraping: bool = True,
        query_count: int = 5,
        month_filter: str = "all",
        region_filter: str = "all",
    ) -> ResearchResult:
        """Synchronous wrapper for research_category."""
        return asyncio.run(
            self.research_category(
                category, use_claude, use_scraping, query_count,
                month_filter, region_filter
            )
        )

    async def research_all(
        self,
        categories: Optional[list[str]] = None,
        use_claude: bool = True,
        use_scraping: bool = True,
    ) -> list[ResearchResult]:
        """Research all categories.

        Args:
            categories: List of categories or None for all
            use_claude: Whether to use Claude API
            use_scraping: Whether to scrape sources

        Returns:
            List of ResearchResult for each category
        """
        if categories is None:
            categories = self.query_generator.get_categories()

        results = []
        for category in categories:
            try:
                result = await self.research_category(
                    category,
                    use_claude=use_claude,
                    use_scraping=use_scraping,
                )
                results.append(result)
            except ResearchError as e:
                logger.error("Research failed for category %s: %s", category, e)
                continue

        return results

    def research_all_sync(
        self,
        categories: Optional[list[str]] = None,
        use_claude: bool = True,
        use_scraping: bool = True,
    ) -> list[ResearchResult]:
        """Synchronous wrapper for research_all."""
        return asyncio.run(
            self.research_all(categories, use_claude, use_scraping)
        )


def run_research(
    category: str,
    use_claude: bool = True,
    use_scraping: bool = True,
) -> ResearchResult:
    """Convenience function to run research for a category.

    Args:
        category: Category to research
        use_claude: Whether to use Claude API
        use_scraping: Whether to scrape sources

    Returns:
        ResearchResult
    """
    with session_scope() as session:
        engine = ResearchEngine(session)
        return engine.research_category_sync(
            category,
            use_claude=use_claude,
            use_scraping=use_scraping,
        )
