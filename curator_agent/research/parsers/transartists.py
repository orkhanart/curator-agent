"""TransArtists residency database parser."""

import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from curator_agent.research.scraper import ScrapedOpportunity, ScrapedPage


class TransArtistsParser:
    """Parser for transartists.org residency listings."""

    BASE_URL = "https://www.transartists.org"

    def parse(self, page: ScrapedPage) -> list[ScrapedOpportunity]:
        """Parse TransArtists page for residencies.

        Args:
            page: Scraped page from TransArtists

        Returns:
            List of extracted opportunities
        """
        soup = BeautifulSoup(page.html, "lxml")
        opportunities = []

        # TransArtists uses list items for residencies
        for item in soup.find_all("div", class_=lambda c: c and "residency" in str(c).lower()):
            opp = self._parse_residency(item, page.url)
            if opp:
                opportunities.append(opp)

        # Also check for table rows (some listings are tabular)
        for row in soup.find_all("tr", class_=lambda c: c and "entry" in str(c).lower()):
            opp = self._parse_row(row, page.url)
            if opp:
                opportunities.append(opp)

        return opportunities

    def _parse_residency(
        self, element, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Parse a residency listing."""
        # Find title
        title_elem = element.find(["h2", "h3", "a", "strong"])
        if not title_elem:
            return None

        title = title_elem.get_text(strip=True)
        if not title:
            return None

        # Find link
        link = element.find("a", href=True)
        url = urljoin(base_url, link["href"]) if link else base_url

        # Find location
        location = None
        loc_elem = element.find(class_=lambda c: c and any(
            x in str(c).lower() for x in ["location", "country", "city"]
        ))
        if loc_elem:
            location = loc_elem.get_text(strip=True)

        # Find deadline
        deadline = self._extract_deadline(element.get_text())

        return ScrapedOpportunity(
            title=title,
            url=url,
            location=location,
            deadline=deadline,
            opp_type="residency",
            source_url=base_url,
        )

    def _parse_row(
        self, row, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Parse a table row listing."""
        cells = row.find_all("td")
        if len(cells) < 2:
            return None

        # First cell usually has title and link
        title_cell = cells[0]
        link = title_cell.find("a", href=True)

        if not link:
            return None

        title = link.get_text(strip=True)
        url = urljoin(base_url, link["href"])

        # Second cell often has location
        location = cells[1].get_text(strip=True) if len(cells) > 1 else None

        return ScrapedOpportunity(
            title=title,
            url=url,
            location=location,
            opp_type="residency",
            source_url=base_url,
        )

    def _extract_deadline(self, text: str) -> Optional[str]:
        """Extract deadline from text."""
        patterns = [
            r"deadline[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
            r"apply by[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
            r"application deadline[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)

        # Check for "rolling" or "open"
        if re.search(r"\b(rolling|open|ongoing)\b", text, re.IGNORECASE):
            return "Rolling"

        return None
