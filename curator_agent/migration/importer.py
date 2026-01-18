"""Migration importer for existing data files.

Imports data from:
- opportunities/*.json (93+ opportunities)
- verified_sources.yaml (70+ sources)
- directories.yaml (15+ directories)
- applications.yaml (tracked applications)
- curators_new_media.json (17 curators → Contact model)
- institutions/*.json (galleries, art centers → Institution model)
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

from curator_agent.config import get_config
from curator_agent.core.database import session_scope
from curator_agent.core.models import (
    Opportunity, Source, Directory, Application,
    Contact, Institution
)
from curator_agent.core.services.deduplication import DeduplicationService
from curator_agent.utils.hashing import generate_id
from curator_agent.utils.date_parser import parse_deadline


logger = logging.getLogger(__name__)


class MigrationImporter:
    """Imports existing data into the SQLite database."""

    def __init__(self, data_dir: Path):
        """Initialize with path to data directory.

        Args:
            data_dir: Path to the data/ directory containing YAML/JSON files
        """
        self.data_dir = data_dir
        self.stats = {
            "opportunities": {"imported": 0, "skipped": 0, "errors": 0},
            "sources": {"imported": 0, "skipped": 0, "errors": 0},
            "directories": {"imported": 0, "skipped": 0, "errors": 0},
            "applications": {"imported": 0, "skipped": 0, "errors": 0},
            "contacts": {"imported": 0, "skipped": 0, "errors": 0},
            "institutions": {"imported": 0, "skipped": 0, "errors": 0},
        }

    def import_all(self, atomic: bool = True) -> dict:
        """Import all data files.

        Args:
            atomic: If True, all imports are in a single transaction (rollback on any error).
                   If False, each entity type is committed separately (legacy behavior).

        Returns:
            Dict with import statistics

        Raises:
            Exception: If atomic=True and any import fails, rolls back and re-raises.
        """
        logger.info("Starting migration from %s (atomic=%s)", self.data_dir, atomic)

        if atomic:
            return self._import_all_atomic()
        else:
            return self._import_all_legacy()

    def _import_all_legacy(self) -> dict:
        """Legacy import: each entity type commits separately."""
        self.import_sources()
        self.import_directories()
        self.import_institutions()
        self.import_contacts()
        self.import_opportunities()
        self.import_applications()

        logger.info("Migration complete: %s", self.stats)
        return self.stats

    def _import_all_atomic(self) -> dict:
        """Atomic import: single transaction, rollback on any error.

        All data is imported in a single transaction. If any error occurs,
        the entire import is rolled back and no changes are persisted.
        """
        with session_scope() as session:
            try:
                # Import all entities within the same session
                self._import_sources_with_session(session)
                self._import_directories_with_session(session)
                self._import_institutions_with_session(session)
                self._import_contacts_with_session(session)
                self._import_opportunities_with_session(session)
                self._import_applications_with_session(session)

                # All succeeded - commit happens automatically at end of session_scope
                logger.info("Atomic migration complete: %s", self.stats)
                return self.stats

            except Exception as e:
                # Rollback happens automatically in session_scope on exception
                logger.error(
                    "Atomic migration failed, rolling back all changes",
                    extra={
                        "extra_data": {
                            "error": str(e),
                            "stats_at_failure": self.stats,
                        }
                    },
                )
                # Reset stats since nothing was committed
                for key in self.stats:
                    self.stats[key] = {"imported": 0, "skipped": 0, "errors": 1}
                raise

    def import_opportunities(self) -> None:
        """Import opportunities from JSON files."""
        opportunities_dir = self.data_dir / "opportunities"
        if not opportunities_dir.exists():
            logger.warning("Opportunities directory not found: %s", opportunities_dir)
            return

        with session_scope() as session:
            dedup = DeduplicationService(session)
            dedup.build_index()

            # Process each JSON file
            for json_file in opportunities_dir.glob("*.json"):
                if json_file.name.startswith("_"):
                    continue  # Skip index files

                try:
                    with open(json_file, "r") as f:
                        data = json.load(f)

                    # Handle different formats
                    if isinstance(data, dict) and "opportunities" in data:
                        opps = data["opportunities"]
                        if isinstance(opps, list):
                            items = opps
                        elif isinstance(opps, dict):
                            # Nested by category
                            items = []
                            for category, cat_items in opps.items():
                                if isinstance(cat_items, list):
                                    for item in cat_items:
                                        item["_category"] = category
                                        items.append(item)
                        else:
                            continue
                    elif isinstance(data, list):
                        items = data
                    else:
                        continue

                    for item in items:
                        self._import_opportunity(session, dedup, item, json_file.stem)

                except json.JSONDecodeError as e:
                    logger.error("Invalid JSON in %s: %s", json_file, e)
                    self.stats["opportunities"]["errors"] += 1
                except Exception as e:
                    logger.error("Error processing %s: %s", json_file, e)
                    self.stats["opportunities"]["errors"] += 1

            session.commit()

    def _import_opportunity(
        self,
        session,
        dedup: DeduplicationService,
        data: dict,
        category: str,
    ) -> None:
        """Import a single opportunity."""
        title = data.get("title", "")
        if not title:
            return

        # Handle organization - could be string or dict
        org = data.get("organization", {})
        if isinstance(org, str):
            org_name = org
            org_url = None
            org_location = None
            org_country = None
        else:
            org_name = org.get("name", "")
            org_url = org.get("url")
            org_location = org.get("location", "")
            org_country = org.get("country", "")

        # Get source URL
        source = data.get("source", {})
        if isinstance(source, str):
            source_url = source
        elif isinstance(source, dict):
            source_url = source.get("url", "")
        else:
            source_url = ""

        # Also check for direct "url" field
        if not source_url:
            source_url = data.get("url", "")

        # Check for duplicates
        dup_result = dedup.check_duplicate(
            title=title,
            org_name=org_name,
            source_url=source_url,
        )

        if dup_result.is_duplicate:
            self.stats["opportunities"]["skipped"] += 1
            return

        # Parse dates
        dates = data.get("dates", {})
        if isinstance(dates, dict):
            deadline_str = dates.get("deadline") or data.get("deadline")
            is_rolling = dates.get("rolling", False)
        else:
            # dates might be a string like "2026-06-12 to 2026-06-21"
            deadline_str = data.get("deadline")
            is_rolling = False

        deadline = None
        if deadline_str:
            deadline_date = parse_deadline(deadline_str)
            if deadline_date:
                deadline = datetime.combine(deadline_date, datetime.min.time())

        # Get category from data or filename
        opp_type = data.get("type") or data.get("_category") or category
        if opp_type:
            opp_type = opp_type.rstrip("s")  # residencies -> residency

        # Get relevance
        relevance = data.get("relevance", {})
        if isinstance(relevance, (int, float)):
            relevance_score = float(relevance)
            relevance_notes = data.get("relevance_reason", "")
        elif isinstance(relevance, str):
            score_map = {"high": 0.85, "medium": 0.55, "low": 0.25}
            relevance_score = score_map.get(relevance.lower(), 0.5)
            relevance_notes = data.get("relevance_reason", "")
        else:
            relevance_score = relevance.get("score", 0.5)
            relevance_notes = relevance.get("notes", "")

        # Generate ID
        opp_id = data.get("id") or generate_id(title, org_name, source_url)

        # Create opportunity
        opportunity = Opportunity(
            id=opp_id,
            notion_id=data.get("notion_id"),
            title=title,
            type=opp_type or "opportunity",
            org_name=org_name or None,
            org_url=org_url,
            org_location=org_location,
            org_country=org_country,
            description=data.get("description", ""),
            benefits=json.dumps(data.get("benefits", [])) if data.get("benefits") else None,
            tags=json.dumps(data.get("tags", [])) if data.get("tags") else None,
            deadline=deadline,
            is_rolling=is_rolling,
            relevance_score=relevance_score,
            relevance_notes=relevance_notes,
            source_url=source_url,
            discovered_by=source.get("discovered_by", "migration") if isinstance(source, dict) else "migration",
            status=data.get("status", "new"),
        )

        session.add(opportunity)
        dedup.add_to_index(opportunity)
        self.stats["opportunities"]["imported"] += 1

    def import_sources(self) -> None:
        """Import sources from verified_sources.yaml."""
        sources_file = self.data_dir / "verified_sources.yaml"
        if not sources_file.exists():
            logger.warning("Sources file not found: %s", sources_file)
            return

        with session_scope() as session:
            try:
                with open(sources_file, "r") as f:
                    data = yaml.safe_load(f)

                if not data:
                    return

                # Handle different formats
                sources_list = []
                if isinstance(data, dict):
                    for category, items in data.items():
                        if isinstance(items, list):
                            for item in items:
                                item["_category"] = category
                                sources_list.append(item)
                elif isinstance(data, list):
                    sources_list = data

                for item in sources_list:
                    self._import_source(session, item)

                session.commit()

            except yaml.YAMLError as e:
                logger.error("Invalid YAML in %s: %s", sources_file, e)
                self.stats["sources"]["errors"] += 1

    def _import_source(self, session, data: dict) -> None:
        """Import a single source."""
        name = data.get("name", "")
        url = data.get("url", "")

        if not name or not url:
            return

        # Check if already exists
        from sqlalchemy import select
        from curator_agent.core.models import Source

        stmt = select(Source).where(Source.url == url)
        existing = session.execute(stmt).scalar_one_or_none()

        if existing:
            self.stats["sources"]["skipped"] += 1
            return

        # Get region as list
        region = data.get("region", [])
        if isinstance(region, str):
            region = [region]

        source = Source(
            name=name,
            url=url,
            category=data.get("_category") or data.get("category"),
            region=json.dumps(region) if region else None,
            verified=data.get("verified", True),
        )

        session.add(source)
        self.stats["sources"]["imported"] += 1

    def import_directories(self) -> None:
        """Import directories from directories.yaml."""
        directories_file = self.data_dir / "directories.yaml"
        if not directories_file.exists():
            logger.warning("Directories file not found: %s", directories_file)
            return

        with session_scope() as session:
            try:
                with open(directories_file, "r") as f:
                    data = yaml.safe_load(f)

                if not data:
                    return

                # Handle different formats
                directories_list = []
                if isinstance(data, dict):
                    for dir_type, items in data.items():
                        if isinstance(items, list):
                            for item in items:
                                item["_type"] = dir_type
                                directories_list.append(item)
                elif isinstance(data, list):
                    directories_list = data

                for item in directories_list:
                    self._import_directory(session, item)

                session.commit()

            except yaml.YAMLError as e:
                logger.error("Invalid YAML in %s: %s", directories_file, e)
                self.stats["directories"]["errors"] += 1

    def _import_directory(self, session, data: dict) -> None:
        """Import a single directory."""
        name = data.get("name", "")
        url = data.get("url", "")

        if not name or not url:
            return

        # Check if already exists
        from sqlalchemy import select
        from curator_agent.core.models import Directory

        stmt = select(Directory).where(Directory.url == url)
        existing = session.execute(stmt).scalar_one_or_none()

        if existing:
            self.stats["directories"]["skipped"] += 1
            return

        directory = Directory(
            name=name,
            url=url,
            type=data.get("_type") or data.get("type"),
            check_frequency=data.get("check_frequency"),
            verified=data.get("verified", True),
        )

        session.add(directory)
        self.stats["directories"]["imported"] += 1

    def import_applications(self) -> None:
        """Import applications from applications.yaml."""
        applications_file = self.data_dir / "applications.yaml"
        if not applications_file.exists():
            logger.warning("Applications file not found: %s", applications_file)
            return

        with session_scope() as session:
            try:
                with open(applications_file, "r") as f:
                    data = yaml.safe_load(f)

                if not data:
                    return

                # Handle different formats
                if isinstance(data, dict):
                    applications = data.get("applications", [])
                elif isinstance(data, list):
                    applications = data
                else:
                    return

                for item in applications:
                    self._import_application(session, item)

                session.commit()

            except yaml.YAMLError as e:
                logger.error("Invalid YAML in %s: %s", applications_file, e)
                self.stats["applications"]["errors"] += 1

    def _import_application(self, session, data: dict) -> None:
        """Import a single application."""
        name = data.get("opportunity_name") or data.get("name", "")
        if not name:
            return

        # Parse deadline
        deadline_str = data.get("deadline")
        deadline = None
        if deadline_str:
            deadline_date = parse_deadline(deadline_str)
            if deadline_date:
                deadline = datetime.combine(deadline_date, datetime.min.time())

        # Parse submitted date
        submitted_str = data.get("submitted_date")
        submitted = None
        if submitted_str:
            submitted_date = parse_deadline(submitted_str)
            if submitted_date:
                submitted = datetime.combine(submitted_date, datetime.min.time())

        application = Application(
            opportunity_name=name,
            organization=data.get("organization"),
            deadline=deadline,
            submitted_date=submitted,
            status=data.get("status", "researching"),
            materials=json.dumps(data.get("materials", {})) if data.get("materials") else None,
            portal_url=data.get("portal_url"),
            notes=data.get("notes"),
        )

        session.add(application)
        self.stats["applications"]["imported"] += 1

    def import_institutions(self) -> None:
        """Import institutions from institutions/*.json files."""
        institutions_dir = self.data_dir / "institutions"
        if not institutions_dir.exists():
            logger.warning("Institutions directory not found: %s", institutions_dir)
            return

        with session_scope() as session:
            from sqlalchemy import select

            for json_file in institutions_dir.glob("*.json"):
                try:
                    with open(json_file, "r") as f:
                        data = json.load(f)

                    # Handle format with "institutions" key
                    if isinstance(data, dict) and "institutions" in data:
                        items = data["institutions"]
                    elif isinstance(data, list):
                        items = data
                    else:
                        continue

                    for item in items:
                        self._import_institution(session, item)

                except json.JSONDecodeError as e:
                    logger.error("Invalid JSON in %s: %s", json_file, e)
                    self.stats["institutions"]["errors"] += 1
                except Exception as e:
                    logger.error("Error processing %s: %s", json_file, e)
                    self.stats["institutions"]["errors"] += 1

            session.commit()

    def _import_institution(self, session, data: dict) -> None:
        """Import a single institution."""
        name = data.get("name", "")
        if not name:
            return

        # Check if already exists
        from sqlalchemy import select

        stmt = select(Institution).where(Institution.name == name)
        existing = session.execute(stmt).scalar_one_or_none()

        if existing:
            self.stats["institutions"]["skipped"] += 1
            return

        # Parse location - could be "City, Country" or separate fields
        location = data.get("location", "")
        city = data.get("city")
        country = data.get("country")

        if not city and location:
            parts = location.split(", ")
            if len(parts) >= 1:
                city = parts[0]
            if len(parts) >= 2:
                country = parts[-1]

        # Get focus areas
        focus = data.get("focus", [])
        if isinstance(focus, list):
            focus_areas = json.dumps(focus)
        else:
            focus_areas = None

        institution = Institution(
            notion_id=data.get("notion_id"),
            name=name,
            type=data.get("type", "gallery"),
            city=city,
            country=country,
            website=data.get("website"),
            email=data.get("contact") if data.get("contact") and "@" in str(data.get("contact", "")) else None,
            description=data.get("notes"),
            focus_areas=focus_areas,
            status=data.get("status", "new"),
            verified=True,
        )

        session.add(institution)
        self.stats["institutions"]["imported"] += 1

    def import_contacts(self) -> None:
        """Import contacts/curators from curators_new_media.json."""
        curators_file = self.data_dir / "curators_new_media.json"
        if not curators_file.exists():
            logger.warning("Curators file not found: %s", curators_file)
            return

        with session_scope() as session:
            try:
                with open(curators_file, "r") as f:
                    data = json.load(f)

                # Handle format with "curators" key
                if isinstance(data, dict) and "curators" in data:
                    items = data["curators"]
                elif isinstance(data, list):
                    items = data
                else:
                    return

                for item in items:
                    self._import_contact(session, item)

                session.commit()

            except json.JSONDecodeError as e:
                logger.error("Invalid JSON in %s: %s", curators_file, e)
                self.stats["contacts"]["errors"] += 1
            except Exception as e:
                logger.error("Error processing %s: %s", curators_file, e)
                self.stats["contacts"]["errors"] += 1

    def _import_contact(self, session, data: dict) -> None:
        """Import a single contact/curator."""
        name = data.get("name", "")
        if not name:
            return

        # Check if already exists
        from sqlalchemy import select

        stmt = select(Contact).where(Contact.name == name)
        existing = session.execute(stmt).scalar_one_or_none()

        if existing:
            self.stats["contacts"]["skipped"] += 1
            return

        # Parse affiliation
        affiliation = data.get("current_affiliation", {})
        org_name = affiliation.get("primary", "")
        role = affiliation.get("role", "curator")

        # Get contact info
        contact_info = data.get("contact", {})
        email = contact_info.get("email") or contact_info.get("institutional_email")
        website = contact_info.get("website")
        linkedin = contact_info.get("linkedin")

        # Get social media
        social = data.get("social_media", {})
        twitter = social.get("twitter")
        instagram = social.get("instagram")
        if not linkedin:
            linkedin = social.get("linkedin")

        # Get specializations as focus areas
        specialization = data.get("specialization", [])
        if isinstance(specialization, list):
            focus_areas = json.dumps(specialization)
        else:
            focus_areas = None

        # Build bio from key info
        bio_parts = []
        if affiliation.get("secondary"):
            bio_parts.append(f"{affiliation.get('secondary_role', 'Role')} at {affiliation.get('secondary')}")

        key_pubs = data.get("key_publications", [])
        if key_pubs:
            pub_titles = [p.get("title", "") for p in key_pubs[:2] if p.get("title")]
            if pub_titles:
                bio_parts.append(f"Publications: {', '.join(pub_titles)}")

        awards = data.get("awards", [])
        if awards:
            bio_parts.append(f"Awards: {', '.join(awards[:2])}")

        bio = ". ".join(bio_parts) if bio_parts else None

        # Get relevance info
        relevance_score = data.get("alignment_score", 0.5)
        relevance_notes = data.get("alignment_notes", "")

        # Get location
        location = data.get("location", "")

        contact = Contact(
            name=name,
            role=role,
            organization_name=org_name,
            email=email,
            website=website,
            linkedin=linkedin,
            instagram=instagram,
            twitter=twitter,
            bio=bio,
            focus_areas=focus_areas,
            location=location,
            relevance_score=relevance_score,
            relevance_notes=relevance_notes,
            status="new",
        )

        session.add(contact)
        self.stats["contacts"]["imported"] += 1


    # -------------------------------------------------------------------------
    # Session-accepting methods for atomic imports
    # These are called by _import_all_atomic() with a shared session
    # -------------------------------------------------------------------------

    def _import_sources_with_session(self, session) -> None:
        """Import sources using provided session (no commit)."""
        sources_file = self.data_dir / "verified_sources.yaml"
        if not sources_file.exists():
            logger.warning("Sources file not found: %s", sources_file)
            return

        try:
            with open(sources_file, "r") as f:
                data = yaml.safe_load(f)

            if not data:
                return

            sources_list = []
            if isinstance(data, dict):
                for category, items in data.items():
                    if isinstance(items, list):
                        for item in items:
                            item["_category"] = category
                            sources_list.append(item)
            elif isinstance(data, list):
                sources_list = data

            for item in sources_list:
                self._import_source(session, item)

        except yaml.YAMLError as e:
            logger.error("Invalid YAML in %s: %s", sources_file, e)
            raise

    def _import_directories_with_session(self, session) -> None:
        """Import directories using provided session (no commit)."""
        directories_file = self.data_dir / "directories.yaml"
        if not directories_file.exists():
            logger.warning("Directories file not found: %s", directories_file)
            return

        try:
            with open(directories_file, "r") as f:
                data = yaml.safe_load(f)

            if not data:
                return

            directories_list = []
            if isinstance(data, dict):
                for dir_type, items in data.items():
                    if isinstance(items, list):
                        for item in items:
                            item["_type"] = dir_type
                            directories_list.append(item)
            elif isinstance(data, list):
                directories_list = data

            for item in directories_list:
                self._import_directory(session, item)

        except yaml.YAMLError as e:
            logger.error("Invalid YAML in %s: %s", directories_file, e)
            raise

    def _import_opportunities_with_session(self, session) -> None:
        """Import opportunities using provided session (no commit)."""
        opportunities_dir = self.data_dir / "opportunities"
        if not opportunities_dir.exists():
            logger.warning("Opportunities directory not found: %s", opportunities_dir)
            return

        dedup = DeduplicationService(session)
        dedup.build_index()

        for json_file in opportunities_dir.glob("*.json"):
            if json_file.name.startswith("_"):
                continue

            try:
                with open(json_file, "r") as f:
                    data = json.load(f)

                if isinstance(data, dict) and "opportunities" in data:
                    opps = data["opportunities"]
                    if isinstance(opps, list):
                        items = opps
                    elif isinstance(opps, dict):
                        items = []
                        for category, cat_items in opps.items():
                            if isinstance(cat_items, list):
                                for item in cat_items:
                                    item["_category"] = category
                                    items.append(item)
                    else:
                        continue
                elif isinstance(data, list):
                    items = data
                else:
                    continue

                for item in items:
                    self._import_opportunity(session, dedup, item, json_file.stem)

            except json.JSONDecodeError as e:
                logger.error("Invalid JSON in %s: %s", json_file, e)
                raise
            except Exception as e:
                logger.error("Error processing %s: %s", json_file, e)
                raise

    def _import_applications_with_session(self, session) -> None:
        """Import applications using provided session (no commit)."""
        applications_file = self.data_dir / "applications.yaml"
        if not applications_file.exists():
            logger.warning("Applications file not found: %s", applications_file)
            return

        try:
            with open(applications_file, "r") as f:
                data = yaml.safe_load(f)

            if not data:
                return

            if isinstance(data, dict):
                applications = data.get("applications", [])
            elif isinstance(data, list):
                applications = data
            else:
                return

            for item in applications:
                self._import_application(session, item)

        except yaml.YAMLError as e:
            logger.error("Invalid YAML in %s: %s", applications_file, e)
            raise

    def _import_institutions_with_session(self, session) -> None:
        """Import institutions using provided session (no commit)."""
        institutions_dir = self.data_dir / "institutions"
        if not institutions_dir.exists():
            logger.warning("Institutions directory not found: %s", institutions_dir)
            return

        for json_file in institutions_dir.glob("*.json"):
            try:
                with open(json_file, "r") as f:
                    data = json.load(f)

                if isinstance(data, dict) and "institutions" in data:
                    items = data["institutions"]
                elif isinstance(data, list):
                    items = data
                else:
                    continue

                for item in items:
                    self._import_institution(session, item)

            except json.JSONDecodeError as e:
                logger.error("Invalid JSON in %s: %s", json_file, e)
                raise
            except Exception as e:
                logger.error("Error processing %s: %s", json_file, e)
                raise

    def _import_contacts_with_session(self, session) -> None:
        """Import contacts using provided session (no commit)."""
        curators_file = self.data_dir / "curators_new_media.json"
        if not curators_file.exists():
            logger.warning("Curators file not found: %s", curators_file)
            return

        try:
            with open(curators_file, "r") as f:
                data = json.load(f)

            if isinstance(data, dict) and "curators" in data:
                items = data["curators"]
            elif isinstance(data, list):
                items = data
            else:
                return

            for item in items:
                self._import_contact(session, item)

        except json.JSONDecodeError as e:
            logger.error("Invalid JSON in %s: %s", curators_file, e)
            raise
        except Exception as e:
            logger.error("Error processing %s: %s", curators_file, e)
            raise


def run_migration(data_dir: Optional[Path] = None) -> dict:
    """Run migration from existing data files.

    Args:
        data_dir: Path to data directory, or None to use default

    Returns:
        Dict with import statistics
    """
    if data_dir is None:
        # Try to find data directory
        config = get_config()
        if config.legacy_data_dir and config.legacy_data_dir.exists():
            data_dir = config.legacy_data_dir
        else:
            # Try relative to project
            data_dir = Path(__file__).parent.parent.parent / "data"

    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    importer = MigrationImporter(data_dir)
    return importer.import_all()
