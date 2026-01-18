"""Notion sync module for Curator Agent."""

from curator_agent.sync.notion_client import NotionClient
from curator_agent.sync.notion_sync import (
    NotionSync,
    SyncStats,
    sync_to_notion,
    sync_to_notion_with_status,
)
from curator_agent.sync.sync_status import (
    LoggingSyncCallback,
    NullSyncCallback,
    SyncCallback,
    SyncState,
    SyncStatus,
)
from curator_agent.sync.conflict_resolver import (
    ConflictInfo,
    ConflictResolution,
    ConflictResolver,
    ConflictStrategy,
)

__all__ = [
    # Notion client
    "NotionClient",
    # Sync service
    "NotionSync",
    "SyncStats",
    "sync_to_notion",
    "sync_to_notion_with_status",
    # Status and callbacks
    "SyncState",
    "SyncStatus",
    "SyncCallback",
    "NullSyncCallback",
    "LoggingSyncCallback",
    # Conflict resolution
    "ConflictInfo",
    "ConflictResolution",
    "ConflictResolver",
    "ConflictStrategy",
]
