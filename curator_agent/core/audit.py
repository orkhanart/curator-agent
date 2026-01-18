"""Audit logging for tracking data changes.

Provides a structured audit trail for all CRUD operations on entities.
Audit logs are stored in a separate JSON-formatted log file.
"""

from enum import Enum
from typing import Any

from curator_agent.core.logging_config import get_audit_logger

audit_logger = get_audit_logger()


class AuditAction(Enum):
    """Types of auditable actions."""

    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    SYNC = "sync"
    IMPORT = "import"
    EXPORT = "export"
    VERIFY = "verify"
    DEDUPE = "dedupe"


def log_audit(
    action: AuditAction,
    entity_type: str,
    entity_id: str,
    user: str = "system",
    changes: dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Log an audit event for data changes.

    Args:
        action: The action performed (create, update, delete, etc.)
        entity_type: Type of entity (opportunity, application, source, etc.)
        entity_id: ID of the entity affected
        user: Who performed the action (default: "system")
        changes: Dictionary of field changes {field: {old: x, new: y}}
        details: Additional context about the operation

    Example:
        >>> log_audit(
        ...     AuditAction.UPDATE,
        ...     "opportunity",
        ...     "opp-123",
        ...     changes={"status": {"old": "new", "new": "applied"}}
        ... )
    """
    extra_data: dict[str, Any] = {
        "action": action.value,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "user": user,
    }

    if changes:
        extra_data["changes"] = changes

    if details:
        extra_data["details"] = details

    audit_logger.info(
        f"{action.value} {entity_type} {entity_id}",
        extra={"extra_data": extra_data},
    )


def log_create(
    entity_type: str,
    entity_id: str,
    data: dict[str, Any] | None = None,
    user: str = "system",
) -> None:
    """Log entity creation.

    Args:
        entity_type: Type of entity created
        entity_id: ID of the new entity
        data: Initial data for the entity
        user: Who created the entity
    """
    log_audit(
        AuditAction.CREATE,
        entity_type,
        entity_id,
        user=user,
        details={"initial_data": data} if data else None,
    )


def log_update(
    entity_type: str,
    entity_id: str,
    changes: dict[str, dict[str, Any]],
    user: str = "system",
) -> None:
    """Log entity update with field changes.

    Args:
        entity_type: Type of entity updated
        entity_id: ID of the updated entity
        changes: Dict of {field_name: {"old": old_value, "new": new_value}}
        user: Who updated the entity
    """
    log_audit(
        AuditAction.UPDATE,
        entity_type,
        entity_id,
        user=user,
        changes=changes,
    )


def log_delete(
    entity_type: str,
    entity_id: str,
    reason: str | None = None,
    user: str = "system",
) -> None:
    """Log entity deletion.

    Args:
        entity_type: Type of entity deleted
        entity_id: ID of the deleted entity
        reason: Why the entity was deleted
        user: Who deleted the entity
    """
    log_audit(
        AuditAction.DELETE,
        entity_type,
        entity_id,
        user=user,
        details={"reason": reason} if reason else None,
    )


def log_sync(
    entity_type: str,
    entity_id: str,
    direction: str,
    status: str,
    details: dict[str, Any] | None = None,
) -> None:
    """Log sync operation with external service.

    Args:
        entity_type: Type of entity synced
        entity_id: ID of the synced entity
        direction: "push" or "pull"
        status: "success", "failed", "skipped"
        details: Additional sync details
    """
    sync_details = {"direction": direction, "status": status}
    if details:
        sync_details.update(details)

    log_audit(
        AuditAction.SYNC,
        entity_type,
        entity_id,
        details=sync_details,
    )


def log_dedupe(
    entity_type: str,
    kept_id: str,
    merged_ids: list[str],
    reason: str,
) -> None:
    """Log deduplication operation.

    Args:
        entity_type: Type of entities deduplicated
        kept_id: ID of the entity that was kept
        merged_ids: IDs of entities that were merged/removed
        reason: Why these were considered duplicates
    """
    log_audit(
        AuditAction.DEDUPE,
        entity_type,
        kept_id,
        details={
            "merged_ids": merged_ids,
            "reason": reason,
        },
    )
