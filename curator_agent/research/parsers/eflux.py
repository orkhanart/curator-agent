"""E-flux announcements parser."""

import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from curator_agent.research.scraper import ScrapedOpportunity, ScrapedPage


class EfluxParser:
    """Parser for e-flux.com announcements."""

    BASE_URL = "https://www.e-flux.com"

    def parse(self, page: ScrapedPage) -> list[ScrapedOpportunity]:
        """Parse e-flux page for opportunities.

        Args:
            page: Scraped page from e-flux

        Returns:
            List of extracted opportunities
        """
        soup = BeautifulSoup(page.html, "lxml")
        opportunities = []

        # E-flux announcements are typically in article elements
        for article in soup.find_all("article"):
            opp = self._parse_article(article, page.url)
            if opp:
                opportunities.append(opp)

        # Also check for announcement listings
        for item in soup.find_all("div", class_=lambda c: c and "announcement" in str(c).lower()):
            opp = self._parse_announcement(item, page.url)
            if opp:
                opportunities.append(opp)

        return opportunities

    def _parse_article(
        self, article, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Parse a single article element."""
        # Find title
        title_elem = article.find(["h1", "h2", "h3", "h4"])
        if not title_elem:
            return None

        title = title_elem.get_text(strip=True)
        if not title or len(title) < 10:
            return None

        # Find link
        link = article.find("a", href=True)
        url = urljoin(base_url, link["href"]) if link else base_url

        # Find organization
        org = None
        org_elem = article.find(class_=lambda c: c and any(
            x in str(c).lower() for x in ["institution", "organizer", "venue"]
        ))
        if org_elem:
            org = org_elem.get_text(strip=True)

        # Find deadline
        deadline = self._extract_deadline(article.get_text())

        return ScrapedOpportunity(
            title=title,
            url=url,
            organization=org,
            deadline=deadline,
            source_url=base_url,
        )

    def _parse_announcement(
        self, element, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Parse an announcement listing."""
        # Similar to article parsing
        title_elem = element.find(["h2", "h3", "a"])
        if not title_elem:
            return None

        title = title_elem.get_text(strip=True)
        if not title:
            return None

        link = element.find("a", href=True)
        url = urljoin(base_url, link["href"]) if link else base_url

        return ScrapedOpportunity(
            title=title,
            url=url,
            source_url=base_url,
        )

    def _extract_deadline(self, text: str) -> Optional[str]:
        """Extract deadline from text."""
        patterns = [
            r"deadline[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
            r"submit by[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
            r"closes?[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)

        return None
