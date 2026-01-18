"""Conflict resolution for bidirectional sync."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from curator_agent.core.logging_config import get_logger

logger = get_logger("sync.conflict_resolver")


class ConflictStrategy(str, Enum):
    """Strategy for resolving sync conflicts."""

    LOCAL_WINS = "local_wins"
    REMOTE_WINS = "remote_wins"
    LAST_WRITE_WINS = "last_write_wins"
    MANUAL = "manual"


@dataclass
class ConflictInfo:
    """Information about a sync conflict."""

    entity_type: str
    entity_id: str
    field: str
    local_value: Any
    remote_value: Any
    local_modified: Optional[datetime]
    remote_modified: Optional[datetime]


@dataclass
class ConflictResolution:
    """Result of conflict resolution."""

    resolved: bool
    chosen_value: Any
    source: str  # "local" or "remote"
    reason: str


class ConflictResolver:
    """Resolves sync conflicts between local and remote data."""

    def __init__(self, strategy: ConflictStrategy = ConflictStrategy.LAST_WRITE_WINS):
        """Initialize with a default strategy.

        Args:
            strategy: Default conflict resolution strategy
        """
        self.strategy = strategy
        self._pending_conflicts: list[ConflictInfo] = []

    def detect_conflict(
        self,
        entity_type: str,
        entity_id: str,
        field: str,
        local_value: Any,
        remote_value: Any,
        local_modified: Optional[datetime] = None,
        remote_modified: Optional[datetime] = None,
    ) -> Optional[ConflictInfo]:
        """Detect if there's a conflict between local and remote values.

        Args:
            entity_type: Type of entity (opportunity, source, etc.)
            entity_id: ID of the entity
            field: Field name with conflict
            local_value: Local value
            remote_value: Remote value
            local_modified: When local was last modified
            remote_modified: When remote was last modified

        Returns:
            ConflictInfo if there's a conflict, None otherwise
        """
        # No conflict if values are equal
        if local_value == remote_value:
            return None

        # No conflict if one is None (it's an update, not conflict)
        if local_value is None or remote_value is None:
            return None

        conflict = ConflictInfo(
            entity_type=entity_type,
            entity_id=entity_id,
            field=field,
            local_value=local_value,
            remote_value=remote_value,
            local_modified=local_modified,
            remote_modified=remote_modified,
        )

        logger.warning(
            "Conflict detected",
            extra={
                "extra_data": {
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "field": field,
                }
            },
        )
        return conflict

    def resolve(
        self,
        conflict: ConflictInfo,
        strategy: Optional[ConflictStrategy] = None,
    ) -> ConflictResolution:
        """Resolve a conflict using the specified strategy.

        Args:
            conflict: Conflict to resolve
            strategy: Strategy to use (defaults to instance strategy)

        Returns:
            ConflictResolution with the chosen value
        """
        strategy = strategy or self.strategy

        if strategy == ConflictStrategy.LOCAL_WINS:
            return ConflictResolution(
                resolved=True,
                chosen_value=conflict.local_value,
                source="local",
                reason="Local always wins",
            )

        elif strategy == ConflictStrategy.REMOTE_WINS:
            return ConflictResolution(
                resolved=True,
                chosen_value=conflict.remote_value,
                source="remote",
                reason="Remote always wins",
            )

        elif strategy == ConflictStrategy.LAST_WRITE_WINS:
            if conflict.local_modified and conflict.remote_modified:
                if conflict.local_modified >= conflict.remote_modified:
                    return ConflictResolution(
                        resolved=True,
                        chosen_value=conflict.local_value,
                        source="local",
                        reason=f"Local modified later ({conflict.local_modified})",
                    )
                else:
                    return ConflictResolution(
                        resolved=True,
                        chosen_value=conflict.remote_value,
                        source="remote",
                        reason=f"Remote modified later ({conflict.remote_modified})",
                    )
            elif conflict.local_modified:
                return ConflictResolution(
                    resolved=True,
                    chosen_value=conflict.local_value,
                    source="local",
                    reason="Only local has modification time",
                )
            elif conflict.remote_modified:
                return ConflictResolution(
                    resolved=True,
                    chosen_value=conflict.remote_value,
                    source="remote",
                    reason="Only remote has modification time",
                )
            else:
                # No timestamps, default to local
                return ConflictResolution(
                    resolved=True,
                    chosen_value=conflict.local_value,
                    source="local",
                    reason="No timestamps available, defaulting to local",
                )

        elif strategy == ConflictStrategy.MANUAL:
            # Add to pending conflicts for manual resolution
            self._pending_conflicts.append(conflict)
            return ConflictResolution(
                resolved=False,
                chosen_value=None,
                source="none",
                reason="Requires manual resolution",
            )

        # Fallback
        resolution = ConflictResolution(
            resolved=True,
            chosen_value=conflict.local_value,
            source="local",
            reason="Fallback to local",
        )
        logger.info(
            "Conflict resolved",
            extra={
                "extra_data": {
                    "entity_type": conflict.entity_type,
                    "entity_id": conflict.entity_id,
                    "field": conflict.field,
                    "source": resolution.source,
                    "reason": resolution.reason,
                }
            },
        )
        return resolution

    def get_pending_conflicts(self) -> list[ConflictInfo]:
        """Get list of conflicts pending manual resolution."""
        return self._pending_conflicts.copy()

    def resolve_manually(
        self, conflict: ConflictInfo, use_local: bool
    ) -> ConflictResolution:
        """Manually resolve a conflict.

        Args:
            conflict: Conflict to resolve
            use_local: True to use local value, False for remote

        Returns:
            ConflictResolution
        """
        # Remove from pending
        if conflict in self._pending_conflicts:
            self._pending_conflicts.remove(conflict)

        if use_local:
            return ConflictResolution(
                resolved=True,
                chosen_value=conflict.local_value,
                source="local",
                reason="Manually chose local",
            )
        else:
            return ConflictResolution(
                resolved=True,
                chosen_value=conflict.remote_value,
                source="remote",
                reason="Manually chose remote",
            )

    def clear_pending(self) -> None:
        """Clear all pending conflicts."""
        self._pending_conflicts.clear()
