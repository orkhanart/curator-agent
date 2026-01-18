"""Weekly research sweep background job."""

import logging
from typing import Optional

from curator_agent.core.database import session_scope
from curator_agent.research.engine import ResearchEngine


logger = logging.getLogger(__name__)

# Callback for research progress
_progress_callback: Optional[callable] = None


def set_progress_callback(callback: callable) -> None:
    """Set callback for research progress updates.

    Args:
        callback: Function(category: str, status: str, stats: dict)
    """
    global _progress_callback
    _progress_callback = callback


def run_research_sweep(
    categories: Optional[list[str]] = None,
    use_claude: bool = True,
    use_scraping: bool = True,
) -> dict:
    """Run weekly research sweep across all categories.

    Args:
        categories: Specific categories or None for all
        use_claude: Whether to use Claude API
        use_scraping: Whether to scrape sources

    Returns:
        Dict with research results by category
    """
    logger.info("Starting weekly research sweep")

    _notify_progress("all", "started", {})

    results = {}

    with session_scope() as session:
        engine = ResearchEngine(session)

        # Get categories
        if categories is None:
            from curator_agent.research.query_generator import QueryGenerator
            categories = QueryGenerator.get_categories()

        total = len(categories)

        for i, category in enumerate(categories):
            logger.info("Researching category %d/%d: %s", i + 1, total, category)
            _notify_progress(category, "in_progress", {"current": i + 1, "total": total})

            try:
                result = engine.research_category_sync(
                    category,
                    use_claude=use_claude,
                    use_scraping=use_scraping,
                    query_count=5,
                )

                results[category] = {
                    "found": result.found,
                    "verified": result.verified,
                    "added": result.added,
                    "duplicates": result.duplicates,
                    "errors": result.errors,
                    "duration": result.duration_seconds,
                }

                _notify_progress(category, "complete", results[category])

            except Exception as e:
                logger.exception("Error researching %s", category)
                results[category] = {"error": str(e)}
                _notify_progress(category, "error", {"error": str(e)})

    # Summary
    total_added = sum(r.get("added", 0) for r in results.values())
    total_errors = sum(1 for r in results.values() if "error" in r)

    logger.info(
        "Research sweep complete: %d categories, %d added, %d errors",
        len(categories),
        total_added,
        total_errors,
    )

    _notify_progress("all", "complete", {
        "categories": len(categories),
        "added": total_added,
        "errors": total_errors,
    })

    return results


def _notify_progress(category: str, status: str, stats: dict) -> None:
    """Notify research progress via callback."""
    if _progress_callback:
        _progress_callback(category, status, stats)
