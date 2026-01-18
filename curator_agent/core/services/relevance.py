"""Relevance scoring engine for opportunities.

Scores opportunities based on artist profile matching:
- HIGH (0.7-1.0): Digital/new media/AI art focus
- MEDIUM (0.4-0.69): Contemporary art with tech component
- LOW (0.1-0.39): Traditional media only
"""

from dataclasses import dataclass
from typing import Optional

from curator_agent.config import get_config
from curator_agent.core.models import Opportunity


@dataclass
class RelevanceResult:
    """Result of relevance scoring."""

    score: float
    matching_tags: list[str]
    notes: str
    level: str  # "high", "medium", "low"


# Artist profile tags (from CLAUDE.md)
HIGH_RELEVANCE_TAGS = [
    "digital art",
    "new media art",
    "new media",
    "AI art",
    "artificial intelligence",
    "machine learning",
    "generative art",
    "computational art",
    "interactive installation",
    "technology art",
    "tech art",
    "data art",
    "algorithmic art",
    "creative coding",
    "code art",
    "virtual reality",
    "augmented reality",
    "mixed reality",
    "immersive art",
    "real-time art",
    "projection mapping",
    "sound art",
    "electronic art",
    "media art",
    "digital installation",
]

MEDIUM_RELEVANCE_TAGS = [
    "contemporary art",
    "interdisciplinary",
    "multidisciplinary",
    "experimental",
    "research-based",
    "cross-disciplinary",
    "video art",
    "animation",
    "photography",
    "sound",
    "performance",
    "installation",
    "sculpture",
    "time-based media",
    "lens-based",
]

LOW_RELEVANCE_TAGS = [
    "painting",
    "drawing",
    "printmaking",
    "ceramics",
    "textile",
    "craft",
    "traditional",
    "figurative",
    "landscape",
    "portrait",
    "still life",
]

# Keywords that boost or reduce score
BOOST_KEYWORDS = [
    "technology",
    "tech",
    "digital",
    "AI",
    "machine learning",
    "neural",
    "algorithm",
    "code",
    "software",
    "interactive",
    "generative",
    "computational",
    "data",
    "innovation",
    "emerging",
    "new media",
]

REDUCE_KEYWORDS = [
    "traditional only",
    "painting only",
    "drawing only",
    "no digital",
    "analog only",
]


class RelevanceEngine:
    """Engine for scoring opportunity relevance to artist profile."""

    def __init__(self):
        config = get_config()
        self.high_threshold = config.research.high_relevance_min
        self.medium_threshold = config.research.medium_relevance_min

    def score(
        self,
        title: str,
        description: Optional[str] = None,
        tags: Optional[list[str]] = None,
        org_name: Optional[str] = None,
        opp_type: Optional[str] = None,
    ) -> RelevanceResult:
        """Score an opportunity's relevance.

        Args:
            title: Opportunity title
            description: Full description text
            tags: Associated tags
            org_name: Organization name
            opp_type: Opportunity type

        Returns:
            RelevanceResult with score, matching tags, and notes
        """
        # Combine all text for analysis
        text_parts = [title or ""]
        if description:
            text_parts.append(description)
        if org_name:
            text_parts.append(org_name)
        if tags:
            text_parts.extend(tags)

        combined_text = " ".join(text_parts).lower()

        matching_tags = []
        score = 0.5  # Default medium score
        notes_parts = []

        # Check for high relevance tags
        high_matches = []
        for tag in HIGH_RELEVANCE_TAGS:
            if tag.lower() in combined_text:
                high_matches.append(tag)

        if high_matches:
            matching_tags.extend(high_matches)
            # More matches = higher score
            score = min(0.7 + (len(high_matches) * 0.05), 1.0)
            notes_parts.append(f"High-relevance keywords: {', '.join(high_matches[:5])}")

        # Check for medium relevance tags
        medium_matches = []
        for tag in MEDIUM_RELEVANCE_TAGS:
            if tag.lower() in combined_text:
                medium_matches.append(tag)

        if medium_matches and not high_matches:
            matching_tags.extend(medium_matches)
            score = min(0.4 + (len(medium_matches) * 0.05), 0.69)
            notes_parts.append(f"Medium-relevance keywords: {', '.join(medium_matches[:5])}")

        # Check for low relevance indicators
        low_matches = []
        for tag in LOW_RELEVANCE_TAGS:
            if tag.lower() in combined_text:
                low_matches.append(tag)

        if low_matches and not high_matches and not medium_matches:
            matching_tags.extend(low_matches)
            score = max(0.1, 0.3 - (len(low_matches) * 0.05))
            notes_parts.append(f"Traditional focus: {', '.join(low_matches[:3])}")

        # Apply boost keywords
        for keyword in BOOST_KEYWORDS:
            if keyword.lower() in combined_text:
                score = min(score + 0.05, 1.0)

        # Apply reduce keywords
        for keyword in REDUCE_KEYWORDS:
            if keyword.lower() in combined_text:
                score = max(score - 0.1, 0.1)
                notes_parts.append(f"Reduced: '{keyword}' found")

        # Type-based adjustments
        if opp_type:
            opp_type_lower = opp_type.lower()
            # Residencies and festivals tend to be more relevant
            if opp_type_lower in ["residency", "festival"]:
                score = min(score + 0.05, 1.0)
            # Some types might be less relevant
            elif opp_type_lower in ["fair"]:
                score = max(score - 0.05, 0.1)

        # Determine level
        if score >= self.high_threshold:
            level = "high"
        elif score >= self.medium_threshold:
            level = "medium"
        else:
            level = "low"

        notes = "; ".join(notes_parts) if notes_parts else "General relevance"

        return RelevanceResult(
            score=round(score, 2),
            matching_tags=matching_tags[:10],  # Limit to 10 tags
            notes=notes,
            level=level,
        )

    def score_opportunity(self, opportunity: Opportunity) -> RelevanceResult:
        """Score an Opportunity model instance."""
        return self.score(
            title=opportunity.title,
            description=opportunity.description,
            tags=opportunity.tags_list if opportunity.tags else None,
            org_name=opportunity.org_name,
            opp_type=opportunity.type,
        )

    def update_opportunity_relevance(self, opportunity: Opportunity) -> RelevanceResult:
        """Score and update an Opportunity model in place."""
        result = self.score_opportunity(opportunity)

        opportunity.relevance_score = result.score
        opportunity.matching_tags_list = result.matching_tags
        opportunity.relevance_notes = result.notes

        return result


def relevance_to_score(relevance: str) -> float:
    """Convert relevance string to numeric score.

    Args:
        relevance: "high", "medium", or "low"

    Returns:
        Numeric score between 0 and 1
    """
    mapping = {
        "high": 0.85,
        "medium": 0.55,
        "low": 0.25,
    }
    return mapping.get(relevance.lower(), 0.5)


def score_to_relevance(score: float) -> str:
    """Convert numeric score to relevance string.

    Args:
        score: Numeric score between 0 and 1

    Returns:
        "high", "medium", or "low"
    """
    config = get_config()
    if score >= config.research.high_relevance_min:
        return "high"
    elif score >= config.research.medium_relevance_min:
        return "medium"
    else:
        return "low"
