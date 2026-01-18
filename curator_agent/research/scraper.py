"""Web scraping module using httpx and BeautifulSoup."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_fixed,
)

from curator_agent.config import get_config
from curator_agent.core.logging_config import get_logger

logger = get_logger("research.scraper")


# HTTP exceptions that are worth retrying (transient failures)
HTTP_RETRYABLE_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx.ConnectError,
    httpx.RemoteProtocolError,
)


@dataclass
class ScrapedPage:
    """Result of scraping a page."""

    url: str
    title: Optional[str]
    content: str
    html: str
    links: list[str]
    status_code: int
    error: Optional[str] = None
    scraped_at: datetime = None

    def __post_init__(self):
        if self.scraped_at is None:
            self.scraped_at = datetime.now()


@dataclass
class ScrapedOpportunity:
    """An opportunity extracted from a scraped page."""

    title: str
    url: str
    organization: Optional[str] = None
    location: Optional[str] = None
    deadline: Optional[str] = None
    description: Optional[str] = None
    opp_type: Optional[str] = None
    source_url: Optional[str] = None


class WebScraper:
    """Async web scraper using httpx."""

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
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
            },
        )

    @staticmethod
    def _create_retry_decorator():
        """Create retry decorator for HTTP requests."""
        return retry(
            retry=retry_if_exception_type(HTTP_RETRYABLE_EXCEPTIONS),
            stop=stop_after_attempt(2),
            wait=wait_fixed(2),
            before_sleep=lambda retry_state: logger.warning(
                "Retrying HTTP request after error, attempt %d",
                retry_state.attempt_number,
                extra={
                    "extra_data": {
                        "attempt": retry_state.attempt_number,
                        "error": str(retry_state.outcome.exception()) if retry_state.outcome else None,
                    }
                },
            ),
            reraise=True,
        )

    async def _fetch_with_retry(self, client: httpx.AsyncClient, url: str) -> httpx.Response:
        """Fetch URL with retry logic for transient failures.

        Retries on: TimeoutException, ConnectError, RemoteProtocolError
        Does NOT retry on: HTTPStatusError (4xx/5xx) - handled by caller
        """
        @self._create_retry_decorator()
        async def _do_fetch():
            response = await client.get(url)
            response.raise_for_status()
            return response

        return await _do_fetch()

    async def fetch_page(self, url: str) -> ScrapedPage:
        """Fetch and parse a single page.

        Args:
            url: URL to fetch

        Returns:
            ScrapedPage with content and metadata
        """
        logger.debug("Fetching page", extra={"extra_data": {"url": url}})
        async with self._get_client() as client:
            try:
                response = await self._fetch_with_retry(client, url)
                logger.debug(
                    "Page fetched successfully",
                    extra={"extra_data": {"url": url, "status_code": response.status_code}},
                )

                soup = BeautifulSoup(response.text, "lxml")

                # Extract title
                title = None
                title_tag = soup.find("title")
                if title_tag:
                    title = title_tag.get_text(strip=True)

                # Extract text content
                # Remove script and style elements
                for element in soup(["script", "style", "nav", "footer", "header"]):
                    element.decompose()

                content = soup.get_text(separator="\n", strip=True)

                # Extract links
                links = []
                for a_tag in soup.find_all("a", href=True):
                    href = a_tag["href"]
                    # Convert relative URLs to absolute
                    absolute_url = urljoin(url, href)
                    if absolute_url.startswith("http"):
                        links.append(absolute_url)

                return ScrapedPage(
                    url=url,
                    title=title,
                    content=content,
                    html=response.text,
                    links=list(set(links)),  # Dedupe
                    status_code=response.status_code,
                )

            except httpx.HTTPStatusError as e:
                logger.warning(
                    "HTTP error fetching page",
                    extra={"extra_data": {"url": url, "status_code": e.response.status_code}},
                )
                return ScrapedPage(
                    url=url,
                    title=None,
                    content="",
                    html="",
                    links=[],
                    status_code=e.response.status_code,
                    error=f"HTTP {e.response.status_code}",
                )
            except httpx.RequestError as e:
                logger.error(
                    "Request error fetching page",
                    extra={"extra_data": {"url": url, "error": str(e)}},
                )
                return ScrapedPage(
                    url=url,
                    title=None,
                    content="",
                    html="",
                    links=[],
                    status_code=0,
                    error=str(e),
                )

    async def fetch_pages(self, urls: list[str]) -> list[ScrapedPage]:
        """Fetch multiple pages concurrently.

        Args:
            urls: List of URLs to fetch

        Returns:
            List of ScrapedPage results
        """
        logger.info(
            "Fetching multiple pages",
            extra={"extra_data": {"url_count": len(urls), "max_concurrent": self.max_concurrent}},
        )
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def fetch_with_semaphore(url: str) -> ScrapedPage:
            async with semaphore:
                return await self.fetch_page(url)

        tasks = [fetch_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks)

        success_count = sum(1 for r in results if r.error is None)
        logger.info(
            "Finished fetching pages",
            extra={"extra_data": {"total": len(urls), "success": success_count, "failed": len(urls) - success_count}},
        )
        return results

    def fetch_page_sync(self, url: str) -> ScrapedPage:
        """Synchronous wrapper for fetch_page."""
        return asyncio.run(self.fetch_page(url))

    def fetch_pages_sync(self, urls: list[str]) -> list[ScrapedPage]:
        """Synchronous wrapper for fetch_pages."""
        return asyncio.run(self.fetch_pages(urls))


class OpportunityExtractor:
    """Extracts opportunity information from scraped pages."""

    # Common deadline-related patterns
    DEADLINE_PATTERNS = [
        r"deadline[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"due[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"closes?[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"submit by[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    ]

    # Blacklisted title patterns - skip these
    BLACKLIST_EXACT = {
        # Navigation & UI elements
        "privacy policy", "privacy settings", "cookie policy", "terms of use",
        "terms and conditions", "contact", "about", "about us", "home", "menu",
        "search", "login", "register", "sign in", "sign up", "newsletter",
        "subscribe", "faq", "help", "legal", "press releases", "publications",
        "our history", "performance", "architecture", "guided tours", "mediaservice",
        "open calls", "see all", "view all", "read more", "learn more",
        "apply", "application", "fellowship", "grant", "residencies",
        "senior staff", "vip relations", "traffic & map", "web residencies",
        # Section headings
        "programs & projects", "guiding principles", "special fellowships",
        "eastern european network", "cooperation fellowship", "air alumni",
        "iea-archive", "iea-editions", "studio research", "press release",
        "public information", "news & stories", "get thenews & stories",
        "online exhibitions", "events", "news", "blog", "archive",
        # Generic labels
        "campus art dubai", "art dubai digital", "art dubai commissions",
        "portrait exhibitions", "digital partners", "fair sponsors",
        "fair partners", "fair supporters", "media partners", "programme supporters",
        "children's programme", "public art strategy", "dubai collection",
        "art dubai group", "undefined undefined",
    }

    BLACKLIST_PATTERNS = [
        "partner", "sponsor", "supporter", "exhibitor", "cookie", "privacy",
        "compliance", "accessibility", "programme", "strategy", "collection",
        "for ios", "for android", "photo:", "notice", "- blog",
        # Suffixes that indicate profile pages not opportunities
        "- past", "- latest", "- upcoming", "- previous", "- archive",
        # Navigation patterns
        "see all ", "view all ", "show more", "load more",
    ]

    # Patterns that indicate artist/person profiles (not opportunities)
    PERSON_SUFFIXES = ["- past", "- latest", "- upcoming", "- previous"]

    # Words that must be in title for it to be valid
    VALID_KEYWORDS = [
        "residency", "grant", "fellowship", "award", "prize", "call",
        "open call", "submission", "deadline", "application", "program",
        "programme", "commission", "biennale", "festival", "exhibition",
        "museum", "center", "centre", "institute", "foundation", "lab",
        "studio", "gallery", "incubator", "accelerator",
    ]

    # Minimum/maximum title length
    MIN_TITLE_LENGTH = 8  # Increased from 5
    MAX_TITLE_LENGTH = 120  # Reduced from 100

    def _is_valid_title(self, title: str) -> bool:
        """Check if a title is valid (not garbage)."""
        if not title:
            return False

        title_clean = title.strip()
        title_lower = title_clean.lower()

        # Length check
        if len(title_clean) < self.MIN_TITLE_LENGTH or len(title_clean) > self.MAX_TITLE_LENGTH:
            return False

        # Exact match blacklist
        if title_lower in self.BLACKLIST_EXACT:
            return False

        # Pattern blacklist
        for pattern in self.BLACKLIST_PATTERNS:
            if pattern in title_lower:
                return False

        # Skip if starts with special characters or numbers only
        if title_clean.startswith('#') or title_clean.startswith('http'):
            return False

        # Skip if looks like a date/event listing
        if title_lower.startswith('event') or title_lower.startswith('submission deadline'):
            return False

        # Skip likely person names (2-3 words, no opportunity keywords)
        words = title_clean.split()
        if 1 <= len(words) <= 3:
            # Short titles must contain at least one valid keyword
            has_keyword = any(kw in title_lower for kw in self.VALID_KEYWORDS)
            # Check if it looks like a person name (Title Case, no punctuation except -)
            looks_like_name = all(
                w[0].isupper() and w[1:].islower() if len(w) > 1 else w.isupper()
                for w in words if w.replace('-', '').replace("'", '').isalpha()
            )
            if looks_like_name and not has_keyword:
                # Likely a person name like "Elizabeth Castaldo" or "Jude Abu Zaineh"
                return False

        # Skip titles ending with person profile suffixes
        for suffix in self.PERSON_SUFFIXES:
            if title_lower.endswith(suffix):
                return False

        return True

    def _is_valid_url(self, url: str) -> bool:
        """Check if URL is valid (not navigation/legal pages)."""
        if not url:
            return False

        url_lower = url.lower()

        # Skip common non-opportunity URLs
        skip_patterns = [
            "/privacy", "/terms", "/cookie", "/legal", "/about",
            "/contact", "/login", "/register", "/faq", "/help",
            "/newsletter", "/subscribe", "tel:", "mailto:",
            "/staff", "/team", "/history", "/accessibility",
        ]

        return not any(pattern in url_lower for pattern in skip_patterns)

    def extract_from_page(
        self, page: ScrapedPage, source_url: str
    ) -> list[ScrapedOpportunity]:
        """Extract opportunities from a scraped page.

        Args:
            page: ScrapedPage to extract from
            source_url: Original source URL

        Returns:
            List of extracted opportunities
        """
        opportunities = []
        seen_titles = set()  # Dedupe within page

        soup = BeautifulSoup(page.html, "lxml")

        # Look for common opportunity listing patterns
        # This is a generic extractor - site-specific parsers will override

        # Pattern 1: Article/item listings
        for article in soup.find_all(["article", "li", "div"], class_=lambda c: c and any(
            x in str(c).lower() for x in ["item", "listing", "opportunity", "call", "entry"]
        )):
            opp = self._extract_opportunity_from_element(article, page.url)
            if opp and opp.title and opp.title.lower() not in seen_titles:
                # Validate title and URL
                if self._is_valid_title(opp.title) and self._is_valid_url(opp.url):
                    opp.source_url = source_url
                    opportunities.append(opp)
                    seen_titles.add(opp.title.lower())

        # Pattern 2: Links with opportunity-related text
        for link in soup.find_all("a", href=True):
            text = link.get_text(strip=True)
            url = urljoin(page.url, link["href"])

            # Skip if already seen or invalid
            if text.lower() in seen_titles:
                continue
            if not self._is_valid_title(text) or not self._is_valid_url(url):
                continue

            if self._is_opportunity_link(text, link["href"]):
                opp = ScrapedOpportunity(
                    title=text,
                    url=url,
                    source_url=source_url,
                )
                opportunities.append(opp)
                seen_titles.add(text.lower())

        return opportunities

    def _extract_opportunity_from_element(
        self, element, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Extract opportunity from a BeautifulSoup element."""
        # Find title
        title = None
        for heading in element.find_all(["h1", "h2", "h3", "h4", "a"]):
            text = heading.get_text(strip=True)
            if text and len(text) > 10:
                title = text
                break

        if not title:
            return None

        # Find URL
        url = None
        link = element.find("a", href=True)
        if link:
            url = urljoin(base_url, link["href"])

        # Find organization
        org = None
        org_elem = element.find(class_=lambda c: c and "org" in str(c).lower())
        if org_elem:
            org = org_elem.get_text(strip=True)

        # Find deadline
        deadline = None
        text = element.get_text()
        import re
        for pattern in self.DEADLINE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                deadline = match.group(1)
                break

        return ScrapedOpportunity(
            title=title,
            url=url or base_url,
            organization=org,
            deadline=deadline,
        )

    def _is_opportunity_link(self, text: str, href: str) -> bool:
        """Check if a link likely points to an opportunity."""
        text_lower = text.lower()
        href_lower = href.lower()

        keywords = [
            "residency",
            "grant",
            "fellowship",
            "open call",
            "submission",
            "apply",
            "deadline",
            "opportunity",
            "award",
            "prize",
        ]

        return any(kw in text_lower or kw in href_lower for kw in keywords)
