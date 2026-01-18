"""Sync status and callback definitions for Notion sync."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Optional, Protocol


class SyncState(str, Enum):
    """State of a sync operation."""

    IDLE = "idle"
    SYNCING = "syncing"
    SUCCESS = "success"
    FAILED = "failed"
    DISABLED = "disabled"


@dataclass
class SyncStatus:
    """Status of a sync operation with progress tracking."""

    state: SyncState
    message: str
    progress: float = 0.0  # 0.0 to 1.0
    items_synced: int = 0
    items_total: int = 0
    items_failed: int = 0
    last_sync: Optional[datetime] = None
    error: Optional[str] = None
    details: list[str] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        """Check if sync is complete (success or failed)."""
        return self.state in (SyncState.SUCCESS, SyncState.FAILED, SyncState.DISABLED)

    @property
    def is_success(self) -> bool:
        """Check if sync completed successfully."""
        return self.state == SyncState.SUCCESS

    def update_progress(self, current: int, total: int) -> None:
        """Update progress based on current/total items."""
        self.items_synced = current
        self.items_total = total
        if total > 0:
            self.progress = min(1.0, current / total)

    def add_error(self, error: str) -> None:
        """Add an error to the details list."""
        self.items_failed += 1
        self.details.append(f"Error: {error}")


class SyncCallback(Protocol):
    """Protocol for sync progress callbacks.

    Implement this protocol to receive sync progress updates.
    All methods are optional - implement only what you need.
    """

    def on_start(self, total_items: int) -> None:
        """Called when sync starts.

        Args:
            total_items: Total number of items to sync
        """
        ...

    def on_progress(self, current: int, total: int, item_name: str) -> None:
        """Called for each item synced.

        Args:
            current: Current item number
            total: Total items to sync
            item_name: Name/title of the item being synced
        """
        ...

    def on_item_success(self, item_id: str, item_name: str) -> None:
        """Called when an item is successfully synced.

        Args:
            item_id: ID of the synced item
            item_name: Name/title of the synced item
        """
        ...

    def on_item_error(self, item_id: str, item_name: str, error: str) -> None:
        """Called when an item fails to sync.

        Args:
            item_id: ID of the failed item
            item_name: Name/title of the failed item
            error: Error message
        """
        ...

    def on_complete(self, status: SyncStatus) -> None:
        """Called when sync completes.

        Args:
            status: Final sync status
        """
        ...

    def on_error(self, error: str) -> None:
        """Called on fatal sync error.

        Args:
            error: Error message
        """
        ...


class NullSyncCallback:
    """No-op callback implementation for when no callback is provided."""

    def on_start(self, total_items: int) -> None:
        pass

    def on_progress(self, current: int, total: int, item_name: str) -> None:
        pass

    def on_item_success(self, item_id: str, item_name: str) -> None:
        pass

    def on_item_error(self, item_id: str, item_name: str, error: str) -> None:
        pass

    def on_complete(self, status: SyncStatus) -> None:
        pass

    def on_error(self, error: str) -> None:
        pass


@dataclass
class LoggingSyncCallback:
    """Callback implementation that logs sync progress."""

    logger: Callable[[str], None] = print

    def on_start(self, total_items: int) -> None:
        self.logger(f"Starting sync of {total_items} items...")

    def on_progress(self, current: int, total: int, item_name: str) -> None:
        percent = (current / total * 100) if total > 0 else 0
        self.logger(f"[{current}/{total}] ({percent:.0f}%) Syncing: {item_name}")

    def on_item_success(self, item_id: str, item_name: str) -> None:
        self.logger(f"  Synced: {item_name}")

    def on_item_error(self, item_id: str, item_name: str, error: str) -> None:
        self.logger(f"  Failed: {item_name} - {error}")

    def on_complete(self, status: SyncStatus) -> None:
        self.logger(
            f"Sync complete: {status.items_synced} synced, "
            f"{status.items_failed} failed"
        )

    def on_error(self, error: str) -> None:
        self.logger(f"Sync failed: {error}")
