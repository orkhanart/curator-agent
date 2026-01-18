"""Bidirectional Notion sync service."""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from curator_agent.config import get_config
from curator_agent.core.exceptions import ConfigurationError, RateLimitError, SyncError
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Opportunity, Source, Directory, SyncLog
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.sources import SourceRepository, DirectoryRepository
from curator_agent.sync.notion_client import NotionClient
from curator_agent.sync.sync_status import (
    NullSyncCallback,
    SyncCallback,
    SyncState,
    SyncStatus,
)
from curator_agent.utils.date_parser import parse_deadline

logger = get_logger("sync.notion_sync")


@dataclass
class SyncStats:
    """Statistics from a sync operation."""

    pushed: int = 0
    pulled: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: int = 0
    details: list = field(default_factory=list)

    def to_sync_status(self, state: SyncState, message: str) -> SyncStatus:
        """Convert to SyncStatus object."""
        total = self.pushed + self.pulled + self.skipped
        return SyncStatus(
            state=state,
            message=message,
            progress=1.0 if state in (SyncState.SUCCESS, SyncState.FAILED) else 0.0,
            items_synced=self.created + self.updated,
            items_total=total,
            items_failed=self.errors,
            last_sync=datetime.now(timezone.utc),
            error=self.details[0] if self.errors > 0 and self.details else None,
            details=self.details,
        )


class NotionSync:
    """Bidirectional sync between local database and Notion."""

    def __init__(
        self,
        session: Session,
        callback: Optional[SyncCallback] = None,
    ):
        """Initialize NotionSync.

        Args:
            session: Database session
            callback: Optional callback for sync progress notifications
        """
        self.session = session
        self.config = get_config()
        self.callback = callback or NullSyncCallback()
        self._configuration_warning_shown = False

        try:
            self.notion = NotionClient()
            logger.info(
                "Notion client initialized successfully",
                extra={"extra_data": {"databases_configured": True}},
            )
        except (ValueError, ConfigurationError) as e:
            self.notion = None
            self._configuration_warning_shown = True
            logger.warning(
                "Notion sync disabled: %s. "
                "Set NOTION_API_KEY in keyring or environment to enable.",
                e,
                extra={"extra_data": {"error": str(e)}},
            )

        # Repositories
        self.opp_repo = OpportunityRepository(session)
        self.source_repo = SourceRepository(session)
        self.dir_repo = DirectoryRepository(session)

    def is_configured(self) -> bool:
        """Check if Notion is configured."""
        return self.notion is not None

    def get_configuration_status(self) -> SyncStatus:
        """Get current configuration status.

        Returns:
            SyncStatus indicating whether sync is available
        """
        if self.is_configured():
            return SyncStatus(
                state=SyncState.IDLE,
                message="Notion sync is configured and ready",
            )
        else:
            return SyncStatus(
                state=SyncState.DISABLED,
                message="Notion API key not configured. Add API key to enable sync.",
                error="Notion API key not configured",
            )

    # Opportunity sync

    def push_opportunities(self) -> SyncStats:
        """Push new/updated opportunities to Notion.

        Returns:
            SyncStats with push results
        """
        if not self.is_configured():
            self.callback.on_error("Notion not configured")
            return SyncStats(errors=1, details=["Notion not configured"])

        stats = SyncStats()
        db_id = self.config.notion.opportunities_db

        # Get opportunities that need syncing
        opportunities = self.opp_repo.get_unsynced()
        total = len(opportunities)

        if total > 0:
            self.callback.on_start(total)
            logger.info(
                "Starting opportunity sync",
                extra={"extra_data": {"total": total, "direction": "push"}},
            )

        for i, opp in enumerate(opportunities, 1):
            self.callback.on_progress(i, total, opp.title)

            try:
                if opp.notion_id:
                    # Update existing
                    self._update_notion_opportunity(opp, db_id)
                    stats.updated += 1
                    action = "updated"
                else:
                    # Create new
                    self._create_notion_opportunity(opp, db_id)
                    stats.created += 1
                    action = "created"

                stats.pushed += 1
                self.callback.on_item_success(opp.id, opp.title)
                self._log_sync("push", "opportunity", opp.id, action)

            except (httpx.HTTPError, SyncError, RateLimitError, KeyError) as e:
                logger.error(
                    "Failed to sync opportunity %s: %s",
                    opp.title,
                    e,
                    extra={"extra_data": {"opportunity_id": opp.id, "error": str(e)}},
                )
                stats.errors += 1
                error_msg = f"Error syncing {opp.title}: {str(e)}"
                stats.details.append(error_msg)
                self.callback.on_item_error(opp.id, opp.title, str(e))
                self._log_sync("push", "opportunity", opp.id, "error", {"error": str(e)})

        self.session.flush()

        if total > 0:
            status = stats.to_sync_status(
                SyncState.SUCCESS if stats.errors == 0 else SyncState.FAILED,
                f"Pushed {stats.pushed} opportunities ({stats.errors} errors)",
            )
            self.callback.on_complete(status)

        return stats

    def _create_notion_opportunity(self, opp: Opportunity, db_id: str) -> None:
        """Create opportunity in Notion."""
        properties = self._opportunity_to_notion_properties(opp)
        result = self.notion.create_page(db_id, properties)
        opp.notion_id = result["id"]
        opp.notion_synced_at = datetime.now(timezone.utc)

    def _update_notion_opportunity(self, opp: Opportunity, db_id: str) -> None:
        """Update opportunity in Notion."""
        properties = self._opportunity_to_notion_properties(opp)
        self.notion.update_page(opp.notion_id, properties)
        opp.notion_synced_at = datetime.now(timezone.utc)

    def _opportunity_to_notion_properties(self, opp: Opportunity) -> dict:
        """Convert opportunity to Notion properties."""
        props = {
            "Name": self.notion.title(opp.title),
            "Type": self.notion.select(opp.type.capitalize()),
            "Status": self.notion.select(opp.status.capitalize()),
            "Relevance": self.notion.number(opp.relevance_score),
        }

        if opp.org_name:
            props["Organization"] = self.notion.rich_text(opp.org_name)

        if opp.org_location:
            props["Location"] = self.notion.rich_text(opp.org_location)

        if opp.deadline:
            props["Deadline"] = self.notion.date(opp.deadline)

        if opp.source_url:
            props["URL"] = self.notion.url(opp.source_url)

        if opp.tags:
            tags = opp.tags_list
            if tags:
                props["Tags"] = self.notion.multi_select(tags[:10])

        return props

    def pull_opportunities(self) -> SyncStats:
        """Pull changes from Notion to local database.

        Returns:
            SyncStats with pull results
        """
        if not self.is_configured():
            return SyncStats(errors=1, details=["Notion not configured"])

        stats = SyncStats()
        db_id = self.config.notion.opportunities_db

        try:
            pages = self.notion.query_database(db_id)
        except (httpx.HTTPError, SyncError) as e:
            logger.error("Failed to query Notion database: %s", e)
            return SyncStats(errors=1, details=[f"Query failed: {str(e)}"])

        for page in pages:
            try:
                notion_id = page["id"]
                opp = self.opp_repo.get_by_notion_id(notion_id)

                if opp:
                    # Check for updates
                    if self._should_pull_update(opp, page):
                        self._update_from_notion(opp, page)
                        stats.updated += 1
                        stats.pulled += 1
                    else:
                        stats.skipped += 1
                else:
                    # New opportunity from Notion
                    new_opp = self._create_from_notion(page)
                    if new_opp:
                        self.opp_repo.create(new_opp)
                        stats.created += 1
                        stats.pulled += 1

                self._log_sync("pull", "opportunity", notion_id, "synced")

            except (httpx.HTTPError, SyncError, KeyError, ValueError) as e:
                logger.error("Failed to pull opportunity %s: %s", notion_id, e)
                stats.errors += 1
                stats.details.append(f"Error: {str(e)}")

        self.session.flush()
        return stats

    def _should_pull_update(self, opp: Opportunity, page: dict) -> bool:
        """Check if we should update local from Notion.

        Uses last-write-wins strategy.
        """
        notion_updated = page.get("last_edited_time", "")
        if not notion_updated:
            return False

        notion_dt = datetime.fromisoformat(notion_updated.replace("Z", "+00:00"))

        if not opp.notion_synced_at:
            return True

        # If Notion was updated after our last sync, pull updates
        return notion_dt > opp.notion_synced_at.replace(tzinfo=notion_dt.tzinfo)

    def _update_from_notion(self, opp: Opportunity, page: dict) -> None:
        """Update opportunity from Notion page."""
        # Only update certain fields from Notion
        status = self.notion.get_select(page, "Status")
        if status:
            opp.status = status.lower()

        opp.notion_synced_at = datetime.now(timezone.utc)

    def _create_from_notion(self, page: dict) -> Optional[Opportunity]:
        """Create new opportunity from Notion page."""
        title = self.notion.get_title(page, "Name")
        if not title:
            return None

        from curator_agent.utils.hashing import generate_id

        opp_type = self.notion.get_select(page, "Type") or "opportunity"
        org = self.notion.get_rich_text(page, "Organization") or ""
        url = self.notion.get_url(page, "URL") or ""

        deadline_str = self.notion.get_date(page, "Deadline")
        deadline = None
        if deadline_str:
            deadline_date = parse_deadline(deadline_str)
            if deadline_date:
                deadline = datetime.combine(deadline_date, datetime.min.time())

        return Opportunity(
            id=generate_id(title, org, url),
            notion_id=page["id"],
            title=title,
            type=opp_type.lower(),
            org_name=org or None,
            org_location=self.notion.get_rich_text(page, "Location") or None,
            source_url=url or None,
            deadline=deadline,
            relevance_score=self.notion.get_number(page, "Relevance") or 0.5,
            status=self.notion.get_select(page, "Status") or "new",
            notion_synced_at=datetime.now(timezone.utc),
        )

    # Source sync

    def push_sources(self) -> SyncStats:
        """Push sources to Notion."""
        if not self.is_configured():
            return SyncStats(errors=1, details=["Notion not configured"])

        stats = SyncStats()
        db_id = self.config.notion.sources_db

        sources = self.source_repo.get_unsynced()

        for source in sources:
            try:
                properties = {
                    "Name": self.notion.title(source.name),
                    "URL": self.notion.url(source.url),
                    "Verified": self.notion.checkbox(source.verified),
                }

                if source.category:
                    properties["Category"] = self.notion.select(source.category)

                if source.region:
                    regions = source.region_list
                    if regions:
                        properties["Region"] = self.notion.multi_select(regions)

                if source.notion_id:
                    self.notion.update_page(source.notion_id, properties)
                    stats.updated += 1
                else:
                    result = self.notion.create_page(db_id, properties)
                    source.notion_id = result["id"]
                    stats.created += 1

                stats.pushed += 1
                self._log_sync("push", "source", str(source.id), "synced")

            except (httpx.HTTPError, SyncError, KeyError) as e:
                logger.error("Failed to sync source %s: %s", source.name, e)
                stats.errors += 1
                stats.details.append(f"Error syncing {source.name}: {str(e)}")

        self.session.flush()
        return stats

    # Directory sync

    def push_directories(self) -> SyncStats:
        """Push directories to Notion."""
        if not self.is_configured():
            return SyncStats(errors=1, details=["Notion not configured"])

        stats = SyncStats()
        db_id = self.config.notion.directories_db

        directories = self.dir_repo.get_all()

        for directory in directories:
            if directory.notion_id:
                stats.skipped += 1
                continue

            try:
                properties = {
                    "Name": self.notion.title(directory.name),
                    "URL": self.notion.url(directory.url),
                    "Verified": self.notion.checkbox(directory.verified),
                }

                if directory.type:
                    properties["Type"] = self.notion.select(directory.type)

                result = self.notion.create_page(db_id, properties)
                directory.notion_id = result["id"]
                stats.created += 1
                stats.pushed += 1

                self._log_sync("push", "directory", str(directory.id), "created")

            except (httpx.HTTPError, SyncError, KeyError) as e:
                logger.error("Failed to sync directory %s: %s", directory.name, e)
                stats.errors += 1
                stats.details.append(f"Error syncing {directory.name}: {str(e)}")

        self.session.flush()
        return stats

    # Full sync

    def sync_all(self) -> dict[str, SyncStats]:
        """Perform full bidirectional sync.

        Returns:
            Dict of entity type to SyncStats
        """
        if not self.is_configured():
            self.callback.on_error("Notion not configured")
            return {
                "opportunities_push": SyncStats(errors=1, details=["Notion not configured"]),
                "sources_push": SyncStats(),
                "directories_push": SyncStats(),
                "opportunities_pull": SyncStats(),
            }

        results = {}

        # Push local changes first
        results["opportunities_push"] = self.push_opportunities()
        results["sources_push"] = self.push_sources()
        results["directories_push"] = self.push_directories()

        # Pull remote changes
        results["opportunities_pull"] = self.pull_opportunities()

        return results

    def sync_all_with_status(self) -> SyncStatus:
        """Perform full sync and return overall status.

        Returns:
            SyncStatus with overall sync results
        """
        if not self.is_configured():
            status = self.get_configuration_status()
            self.callback.on_error(status.error or "Notion not configured")
            return status

        logger.info("Starting full Notion sync")

        results = self.sync_all()

        # Aggregate stats
        total_synced = sum(r.created + r.updated for r in results.values())
        total_errors = sum(r.errors for r in results.values())
        all_details = []
        for r in results.values():
            all_details.extend(r.details)

        state = SyncState.SUCCESS if total_errors == 0 else SyncState.FAILED
        message = (
            f"Synced {total_synced} items"
            if total_errors == 0
            else f"Synced {total_synced} items with {total_errors} errors"
        )

        status = SyncStatus(
            state=state,
            message=message,
            progress=1.0,
            items_synced=total_synced,
            items_total=total_synced + total_errors,
            items_failed=total_errors,
            last_sync=datetime.now(timezone.utc),
            error=all_details[0] if all_details else None,
            details=all_details,
        )

        logger.info(
            "Full Notion sync complete",
            extra={
                "extra_data": {
                    "total_synced": total_synced,
                    "total_errors": total_errors,
                    "state": state.value,
                }
            },
        )

        return status

    def _log_sync(
        self,
        direction: str,
        entity_type: str,
        entity_id: str,
        action: str,
        details: Optional[dict] = None,
    ) -> None:
        """Log sync operation to database.

        Args:
            direction: Sync direction ('push' or 'pull')
            entity_type: Type of entity (opportunity, source, directory)
            entity_id: ID of the entity
            action: Action performed (created, updated, synced, error)
            details: Optional details dict (will be JSON encoded)
        """
        log = SyncLog(
            direction=direction,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            details=json.dumps(details) if details else None,
        )
        self.session.add(log)

        logger.debug(
            "Sync operation logged",
            extra={
                "extra_data": {
                    "direction": direction,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "action": action,
                }
            },
        )


def sync_to_notion(
    session: Session,
    callback: Optional[SyncCallback] = None,
) -> dict[str, SyncStats]:
    """Convenience function to run full sync.

    Args:
        session: Database session
        callback: Optional callback for progress notifications

    Returns:
        Dict of sync results
    """
    sync = NotionSync(session, callback=callback)
    return sync.sync_all()


def sync_to_notion_with_status(
    session: Session,
    callback: Optional[SyncCallback] = None,
) -> SyncStatus:
    """Convenience function to run full sync and return status.

    Args:
        session: Database session
        callback: Optional callback for progress notifications

    Returns:
        SyncStatus with overall results
    """
    sync = NotionSync(session, callback=callback)
    return sync.sync_all_with_status()
