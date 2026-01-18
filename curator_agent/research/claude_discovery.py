"""Claude API integration for intelligent opportunity discovery."""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from anthropic import Anthropic

from curator_agent.config import get_config
from curator_agent.core.logging_config import get_logger
from curator_agent.utils.retry import with_claude_retry

logger = get_logger("research.claude_discovery")


@dataclass
class DiscoveredOpportunity:
    """An opportunity discovered via Claude API."""

    title: str
    url: str
    organization: Optional[str] = None
    location: Optional[str] = None
    deadline: Optional[str] = None
    description: Optional[str] = None
    relevance: str = "medium"
    relevance_reason: Optional[str] = None
    opp_type: Optional[str] = None
    benefits: Optional[list[str]] = None
    discovered_at: datetime = None

    def __post_init__(self):
        if self.discovered_at is None:
            self.discovered_at = datetime.now()

    def to_dict(self) -> dict:
        """Convert to dictionary for database insertion."""
        return {
            "title": self.title,
            "url": self.url,
            "organization": self.organization,
            "location": self.location,
            "deadline": self.deadline,
            "description": self.description,
            "relevance": self.relevance,
            "relevance_reason": self.relevance_reason,
            "benefits": self.benefits or [],
        }


DISCOVERY_SYSTEM_PROMPT = """You are an art opportunity researcher specializing in new media, AI, and digital art.

Your task is to search for art opportunities and return structured data about them.

For each opportunity found, provide:
1. Title (exact name of the opportunity)
2. URL (direct link to application page)
3. Organization (who is offering it)
4. Location (city, country)
5. Deadline (in format: Month DD, YYYY or "Rolling")
6. Relevance (high/medium/low based on fit with new media/AI/digital art)
7. Relevance reason (why it's relevant or not)
8. Benefits (what artists receive - funding, accommodation, studio, etc.)

IMPORTANT:
- Only include opportunities with verifiable URLs
- Only include opportunities that are currently open or opening soon
- Focus on opportunities for new media art, digital art, AI art, generative art
- Prioritize residencies, grants, festivals, exhibitions, and awards
- Do not guess or fabricate information

Return the opportunities as a JSON array."""


DISCOVERY_USER_PROMPT_TEMPLATE = """Search for: {query}

Category: {category}
Focus: Art opportunities for new media artists, AI art, generative art, digital installations

Find 5-10 relevant opportunities that match this search. Return as JSON:

```json
[
  {{
    "title": "Opportunity Name",
    "url": "https://...",
    "organization": "Org Name",
    "location": "City, Country",
    "deadline": "Month DD, YYYY",
    "relevance": "high|medium|low",
    "relevance_reason": "Why this is relevant...",
    "type": "residency|grant|festival|exhibition|award|conference",
    "benefits": ["Funding amount", "Studio space", "Accommodation", etc.]
  }}
]
```"""


class ClaudeDiscovery:
    """Uses Claude API for intelligent opportunity discovery."""

    def __init__(self):
        config = get_config()
        api_key = config.get_api_key("claude")
        if not api_key:
            raise ValueError("Claude API key not configured")

        self.client = Anthropic(api_key=api_key)
        self.model = config.claude.model
        self.max_tokens = config.claude.max_tokens

    def discover(
        self,
        query: str,
        category: str = "opportunities",
    ) -> list[DiscoveredOpportunity]:
        """Discover opportunities using Claude.

        Args:
            query: Search query
            category: Opportunity category

        Returns:
            List of discovered opportunities
        """
        prompt = DISCOVERY_USER_PROMPT_TEMPLATE.format(
            query=query,
            category=category,
        )

        logger.info(
            "Starting Claude discovery",
            extra={"extra_data": {"query": query[:100], "category": category}},
        )

        response = self._call_claude_api(
            system=DISCOVERY_SYSTEM_PROMPT,
            prompt=prompt,
            max_tokens=self.max_tokens,
        )

        # Extract JSON from response
        content = response.content[0].text
        opportunities = self._parse_response(content)

        logger.info(
            "Claude discovery complete",
            extra={"extra_data": {"query": query[:50], "found": len(opportunities)}},
        )

        return opportunities

    @with_claude_retry
    def _call_claude_api(
        self,
        system: str,
        prompt: str,
        max_tokens: int,
    ):
        """Make a Claude API call with retry logic.

        This method is wrapped with retry decorator to handle transient failures.
        """
        return self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )

    def _parse_response(self, content: str) -> list[DiscoveredOpportunity]:
        """Parse Claude's response into DiscoveredOpportunity objects."""
        # Extract JSON from markdown code block if present
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", content)
        if json_match:
            json_str = json_match.group(1)
        else:
            # Try to find JSON array directly
            json_match = re.search(r"\[[\s\S]*\]", content)
            if json_match:
                json_str = json_match.group(0)
            else:
                logger.warning(
                    "No JSON found in Claude response",
                    extra={"extra_data": {"content_preview": content[:200]}},
                )
                return []

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(
                "Failed to parse JSON from Claude response",
                extra={"extra_data": {"error": str(e), "json_preview": json_str[:200]}},
            )
            return []

        opportunities = []
        for item in data:
            if not isinstance(item, dict):
                continue

            # Validate required fields
            if not item.get("title") or not item.get("url"):
                continue

            opp = DiscoveredOpportunity(
                title=item.get("title", ""),
                url=item.get("url", ""),
                organization=item.get("organization"),
                location=item.get("location"),
                deadline=item.get("deadline"),
                description=item.get("relevance_reason"),
                relevance=item.get("relevance", "medium"),
                relevance_reason=item.get("relevance_reason"),
                opp_type=item.get("type"),
                benefits=item.get("benefits"),
            )
            opportunities.append(opp)

        return opportunities

    def verify_and_enrich(
        self, url: str, basic_info: Optional[dict] = None
    ) -> Optional[DiscoveredOpportunity]:
        """Fetch and verify a specific opportunity URL.

        Args:
            url: URL to verify and enrich
            basic_info: Optional basic info already known

        Returns:
            Enriched opportunity or None if invalid
        """
        prompt = f"""Analyze this art opportunity page and extract detailed information:

URL: {url}

Extract:
1. Official title
2. Organizing institution
3. Location (city, country)
4. Application deadline
5. Key benefits for artists
6. Eligibility requirements
7. Why it's relevant for new media/AI artists (high/medium/low relevance)

Return as JSON:
```json
{{
  "title": "...",
  "organization": "...",
  "location": "...",
  "deadline": "...",
  "benefits": ["..."],
  "eligibility": ["..."],
  "relevance": "high|medium|low",
  "relevance_reason": "..."
}}
```

If the URL is broken or not an art opportunity, return:
```json
{{"error": "reason"}}
```"""

        logger.info(
            "Verifying and enriching URL",
            extra={"extra_data": {"url": url}},
        )

        response = self._call_claude_api(
            system="You are an art opportunity researcher. Extract structured information from opportunity pages.",
            prompt=prompt,
            max_tokens=1024,
        )

        content = response.content[0].text
        result = self._parse_single_opportunity(content, url)

        if result:
            logger.info(
                "URL verification successful",
                extra={"extra_data": {"url": url, "title": result.title}},
            )
        else:
            logger.warning(
                "URL verification failed or not an opportunity",
                extra={"extra_data": {"url": url}},
            )

        return result

    def _parse_single_opportunity(
        self, content: str, url: str
    ) -> Optional[DiscoveredOpportunity]:
        """Parse a single opportunity from response."""
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", content)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_match = re.search(r"\{[\s\S]*\}", content)
            if json_match:
                json_str = json_match.group(0)
            else:
                logger.warning(
                    "No JSON found in single opportunity response",
                    extra={"extra_data": {"url": url, "content_preview": content[:200]}},
                )
                return None

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.warning(
                "Failed to parse JSON for single opportunity",
                extra={"extra_data": {"url": url, "error": str(e), "json_preview": json_str[:200]}},
            )
            return None

        if "error" in data:
            logger.info(
                "Claude reported error for URL",
                extra={"extra_data": {"url": url, "error": data.get("error")}},
            )
            return None

        return DiscoveredOpportunity(
            title=data.get("title", ""),
            url=url,
            organization=data.get("organization"),
            location=data.get("location"),
            deadline=data.get("deadline"),
            relevance=data.get("relevance", "medium"),
            relevance_reason=data.get("relevance_reason"),
            benefits=data.get("benefits"),
        )
