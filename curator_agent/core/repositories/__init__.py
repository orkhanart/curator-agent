"""Repository classes for database operations."""

from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.core.repositories.contacts import ContactRepository
from curator_agent.core.repositories.events import EventRepository
from curator_agent.core.repositories.institutions import InstitutionRepository
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.partnerships import PartnershipRepository
from curator_agent.core.repositories.sources import SourceRepository

__all__ = [
    "ApplicationRepository",
    "ContactRepository",
    "EventRepository",
    "InstitutionRepository",
    "OpportunityRepository",
    "PartnershipRepository",
    "SourceRepository",
]
