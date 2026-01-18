"""Research module for discovering art opportunities."""

from curator_agent.research.engine import ResearchEngine, ResearchResult, run_research
from curator_agent.research.entity_router import (
    EntityRouter,
    EntityType,
    RoutingResult,
    get_entity_type,
    CATEGORY_ENTITY_MAP,
)
from curator_agent.research.query_generator import QueryGenerator

__all__ = [
    "ResearchEngine",
    "ResearchResult",
    "run_research",
    "EntityRouter",
    "EntityType",
    "RoutingResult",
    "get_entity_type",
    "CATEGORY_ENTITY_MAP",
    "QueryGenerator",
]
