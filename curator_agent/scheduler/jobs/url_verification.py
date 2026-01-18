"""URL verification background job."""

import logging
import random

from curator_agent.core.database import session_scope
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.research.verifier import VerificationService


logger = logging.getLogger(__name__)


def run_url_verification(sample_size: int = 20) -> dict:
    """Run URL verification on a sample of opportunities.

    Verifies 10% of opportunities (or specified sample size) to
    check if URLs are still active.

    Args:
        sample_size: Number of opportunities to verify

    Returns:
        Dict with verification results
    """
    logger.info("Running URL verification (sample size: %d)", sample_size)

    with session_scope() as session:
        repo = OpportunityRepository(session)
        verifier = VerificationService(session)

        # Get opportunities that need verification
        opportunities = repo.get_needs_verification(days_since_check=7)

        if not opportunities:
            logger.info("No opportunities need verification")
            return {"checked": 0, "active": 0, "broken": 0}

        # Take a random sample
        sample = random.sample(
            opportunities,
            min(sample_size, len(opportunities))
        )

        logger.info("Verifying %d URLs", len(sample))

        # Run verification
        results = verifier.verify_batch_sync(sample, update_db=True)

        # Count results
        active = sum(1 for r in results.values() if r.is_valid)
        broken = len(results) - active

        logger.info(
            "URL verification complete: %d checked, %d active, %d broken",
            len(results),
            active,
            broken,
        )

        return {
            "checked": len(results),
            "active": active,
            "broken": broken,
        }
