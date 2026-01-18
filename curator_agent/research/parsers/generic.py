"""Generic opportunity parser for unknown sites."""

import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from curator_agent.research.scraper import ScrapedOpportunity, ScrapedPage


class GenericParser:
    """Generic parser that works across various sites."""

    # Keywords that indicate opportunity listings
    OPPORTUNITY_KEYWORDS = [
        "residency",
        "grant",
        "fellowship",
        "open call",
        "call for",
        "submissions",
        "apply now",
        "deadline",
        "artists wanted",
        "opportunity",
        "award",
        "prize",
        "commission",
    ]

    # Common deadline patterns
    DEADLINE_PATTERNS = [
        r"deadline[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"due[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"closes?[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"submit by[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"apply by[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"until[:\s]+([A-Za-z]+ \d{1,2},? \d{4})",
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        r"(\d{1,2} [A-Za-z]+ \d{4})",
    ]

    def parse(self, page: ScrapedPage) -> list[ScrapedOpportunity]:
        """Parse a generic page for opportunities.

        Args:
            page: Scraped page

        Returns:
            List of extracted opportunities
        """
        soup = BeautifulSoup(page.html, "lxml")
        opportunities = []

        # Strategy 1: Look for article/item containers
        for container in self._find_containers(soup):
            opp = self._parse_container(container, page.url)
            if opp:
                opportunities.append(opp)

        # Strategy 2: Look for opportunity links
        for link in self._find_opportunity_links(soup):
            opp = self._parse_link(link, page.url)
            if opp and opp not in opportunities:
                opportunities.append(opp)

        return opportunities

    def _find_containers(self, soup: BeautifulSoup) -> list:
        """Find potential opportunity containers."""
        containers = []

        # Common container patterns
        selectors = [
            "article",
            "div.item",
            "div.listing",
            "div.opportunity",
            "div.entry",
            "div.post",
            "li.opportunity",
            "li.listing",
        ]

        for selector in selectors:
            containers.extend(soup.select(selector))

        # Also find divs/articles with opportunity keywords in class
        for elem in soup.find_all(["div", "article", "li"]):
            classes = " ".join(elem.get("class", []))
            if any(kw in classes.lower() for kw in ["call", "opportunity", "residency", "grant"]):
                if elem not in containers:
                    containers.append(elem)

        return containers

    def _find_opportunity_links(self, soup: BeautifulSoup) -> list:
        """Find links that look like opportunities."""
        links = []

        for a in soup.find_all("a", href=True):
            text = a.get_text(strip=True).lower()
            href = a["href"].lower()

            # Check if link text or href contains opportunity keywords
            if any(kw in text or kw in href for kw in self.OPPORTUNITY_KEYWORDS):
                links.append(a)

        return links

    def _parse_container(
        self, container, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Parse a container element for opportunity info."""
        # Find title (heading or strong link)
        title = None
        for elem in container.find_all(["h1", "h2", "h3", "h4", "a", "strong"]):
            text = elem.get_text(strip=True)
            if text and len(text) > 10 and len(text) < 200:
                title = text
                break

        if not title:
            return None

        # Check if it looks like an opportunity
        container_text = container.get_text().lower()
        if not any(kw in container_text for kw in self.OPPORTUNITY_KEYWORDS):
            return None

        # Find URL
        link = container.find("a", href=True)
        url = urljoin(base_url, link["href"]) if link else base_url

        # Find organization
        org = self._extract_organization(container)

        # Find location
        location = self._extract_location(container)

        # Find deadline
        deadline = self._extract_deadline(container.get_text())

        # Determine type
        opp_type = self._determine_type(container_text)

        return ScrapedOpportunity(
            title=title,
            url=url,
            organization=org,
            location=location,
            deadline=deadline,
            opp_type=opp_type,
            source_url=base_url,
        )

    def _parse_link(
        self, link, base_url: str
    ) -> Optional[ScrapedOpportunity]:
        """Parse a link element."""
        title = link.get_text(strip=True)
        if not title or len(title) < 10:
            return None

        url = urljoin(base_url, link["href"])

        return ScrapedOpportunity(
            title=title,
            url=url,
            source_url=base_url,
        )

    def _extract_organization(self, container) -> Optional[str]:
        """Extract organization name from container."""
        for elem in container.find_all(class_=lambda c: c and any(
            x in str(c).lower() for x in ["org", "institution", "venue", "host"]
        )):
            text = elem.get_text(strip=True)
            if text and len(text) > 3:
                return text
        return None

    def _extract_location(self, container) -> Optional[str]:
        """Extract location from container."""
        for elem in container.find_all(class_=lambda c: c and any(
            x in str(c).lower() for x in ["location", "city", "country", "place"]
        )):
            text = elem.get_text(strip=True)
            if text and len(text) > 2:
                return text
        return None

    def _extract_deadline(self, text: str) -> Optional[str]:
        """Extract deadline from text."""
        for pattern in self.DEADLINE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)

        # Check for rolling/ongoing
        if re.search(r"\b(rolling|ongoing|open|continuous)\b", text, re.IGNORECASE):
            return "Rolling"

        return None

    def _determine_type(self, text: str) -> str:
        """Determine opportunity type from text."""
        type_keywords = {
            "residency": ["residency", "artist-in-residence", "studio"],
            "grant": ["grant", "funding", "support"],
            "fellowship": ["fellowship"],
            "award": ["award", "prize", "competition"],
            "exhibition": ["exhibition", "solo show", "group show"],
            "festival": ["festival", "biennale", "triennial"],
            "conference": ["conference", "symposium", "summit"],
        }

        for opp_type, keywords in type_keywords.items():
            if any(kw in text for kw in keywords):
                return opp_type

        return "opportunity"
