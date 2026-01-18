"""URL verification service for opportunities."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

import httpx

from curator_agent.config import get_config
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Opportunity

logger = get_logger("research.verifier")


class URLStatus(str, Enum):
    """URL verification status."""

    ACTIVE = "active"
    BROKEN = "broken"
    MOVED = "moved"
    TIMEOUT = "timeout"
    UNKNOWN = "unknown"


@dataclass
class VerificationResult:
    """Result of URL verification."""

    url: str
    status: URLStatus
    status_code: Optional[int] = None
    redirect_url: Optional[str] = None
    error: Optional[str] = None
    verified_at: datetime = None

    def __post_init__(self):
        if self.verified_at is None:
            self.verified_at = datetime.now()

    @property
    def is_valid(self) -> bool:
        """Check if URL is still valid (active or moved)."""
        return self.status in (URLStatus.ACTIVE, URLStatus.MOVED)


class URLVerifier:
    """Verifies URLs are still active."""

    def __init__(self):
        config = get_config()
        self.timeout = config.research.request_timeout
        self.user_agent = config.research.user_agent
        self.max_concurrent = config.research.max_concurrent_requests

    def _get_client(self) -> httpx.AsyncClient:
        """Create a new async HTTP client."""
        return httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=True,
            headers={
                "User-Agent": self.user_agent,
            },
        )

    async def verify_url(self, url: str) -> VerificationResult:
        """Verify a single URL.

        Args:
            url: URL to verify

        Returns:
            VerificationResult with status and details
        """
        logger.debug("Verifying URL", extra={"extra_data": {"url": url}})
        async with self._get_client() as client:
            try:
                response = await client.head(url)

                # Check for redirects
                if response.history:
                    # There was a redirect
                    final_url = str(response.url)
                    if final_url != url:
                        logger.info(
                            "URL redirected",
                            extra={"extra_data": {"url": url, "redirect_url": final_url}},
                        )
                        return VerificationResult(
                            url=url,
                            status=URLStatus.MOVED,
                            status_code=response.status_code,
                            redirect_url=final_url,
                        )

                if response.status_code < 400:
                    logger.debug(
                        "URL verified active",
                        extra={"extra_data": {"url": url, "status_code": response.status_code}},
                    )
                    return VerificationResult(
                        url=url,
                        status=URLStatus.ACTIVE,
                        status_code=response.status_code,
                    )
                else:
                    logger.warning(
                        "URL returned error status",
                        extra={"extra_data": {"url": url, "status_code": response.status_code}},
                    )
                    return VerificationResult(
                        url=url,
                        status=URLStatus.BROKEN,
                        status_code=response.status_code,
                        error=f"HTTP {response.status_code}",
                    )

            except httpx.TimeoutException:
                logger.warning("URL verification timed out", extra={"extra_data": {"url": url}})
                return VerificationResult(
                    url=url,
                    status=URLStatus.TIMEOUT,
                    error="Request timed out",
                )
            except httpx.RequestError as e:
                logger.error(
                    "URL verification failed",
                    extra={"extra_data": {"url": url, "error": str(e)}},
                )
                return VerificationResult(
                    url=url,
                    status=URLStatus.BROKEN,
                    error=str(e),
                )

    async def verify_urls(self, urls: list[str]) -> list[VerificationResult]:
        """Verify multiple URLs concurrently.

        Args:
            urls: List of URLs to verify

        Returns:
            List of VerificationResult
        """
        logger.info(
            "Starting batch URL verification",
            extra={"extra_data": {"url_count": len(urls)}},
        )
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def verify_with_semaphore(url: str) -> VerificationResult:
            async with semaphore:
                return await self.verify_url(url)

        tasks = [verify_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks)

        # Count results by status
        status_counts = {}
        for r in results:
            status_counts[r.status.value] = status_counts.get(r.status.value, 0) + 1

        logger.info(
            "Batch verification complete",
            extra={"extra_data": {"total": len(urls), "results": status_counts}},
        )
        return results

    def verify_url_sync(self, url: str) -> VerificationResult:
        """Synchronous wrapper for verify_url."""
        return asyncio.run(self.verify_url(url))

    def verify_urls_sync(self, urls: list[str]) -> list[VerificationResult]:
        """Synchronous wrapper for verify_urls."""
        return asyncio.run(self.verify_urls(urls))

    async def verify_opportunity(self, opportunity: Opportunity) -> VerificationResult:
        """Verify an opportunity's source URL.

        Args:
            opportunity: Opportunity to verify

        Returns:
            VerificationResult
        """
        if not opportunity.source_url:
            return VerificationResult(
                url="",
                status=URLStatus.UNKNOWN,
                error="No URL to verify",
            )

        return await self.verify_url(opportunity.source_url)

    def update_opportunity_status(
        self, opportunity: Opportunity, result: VerificationResult
    ) -> None:
        """Update opportunity with verification result.

        Args:
            opportunity: Opportunity to update
            result: Verification result
        """
        opportunity.url_status = result.status.value
        opportunity.last_checked = result.verified_at

        if result.status == URLStatus.MOVED and result.redirect_url:
            # Update to new URL
            opportunity.source_url = result.redirect_url


class VerificationService:
    """Service for batch URL verification."""

    def __init__(self, session):
        self.session = session
        self.verifier = URLVerifier()

    async def verify_batch(
        self,
        opportunities: list[Opportunity],
        update_db: bool = True,
    ) -> dict[str, VerificationResult]:
        """Verify a batch of opportunities.

        Args:
            opportunities: List of opportunities to verify
            update_db: Whether to update the database with results

        Returns:
            Dict mapping opportunity IDs to verification results
        """
        # Collect URLs
        url_to_opp = {}
        for opp in opportunities:
            if opp.source_url:
                url_to_opp[opp.source_url] = opp

        if not url_to_opp:
            return {}

        # Verify all URLs
        results = await self.verifier.verify_urls(list(url_to_opp.keys()))

        # Map results back to opportunities
        result_map = {}
        for result in results:
            opp = url_to_opp.get(result.url)
            if opp:
                result_map[opp.id] = result
                if update_db:
                    self.verifier.update_opportunity_status(opp, result)

        if update_db:
            self.session.flush()

        return result_map

    def verify_batch_sync(
        self,
        opportunities: list[Opportunity],
        update_db: bool = True,
    ) -> dict[str, VerificationResult]:
        """Synchronous wrapper for verify_batch."""
        return asyncio.run(self.verify_batch(opportunities, update_db))
