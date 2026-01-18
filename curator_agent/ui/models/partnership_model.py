"""Table model for Partnership entities."""

from typing import Any, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from curator_agent.core.models import Partnership


class PartnershipTableModel(QAbstractTableModel):
    """Table model for displaying partnerships."""

    COLUMNS = ["Name", "Organization", "Type", "Deadline", "Status", "Relevance"]

    def __init__(self, partnerships: Optional[list[Partnership]] = None) -> None:
        super().__init__()
        self._data: list[Partnership] = partnerships or []

    def set_data(self, partnerships: list[Partnership]) -> None:
        """Update the model data."""
        self.beginResetModel()
        self._data = partnerships
        self.endResetModel()

    def get_partnership(self, row: int) -> Optional[Partnership]:
        """Get partnership at row."""
        if 0 <= row < len(self._data):
            return self._data[row]
        return None

    def get_partnership_by_id(self, partnership_id: int) -> Optional[Partnership]:
        """Get partnership by ID."""
        for partner in self._data:
            if partner.id == partnership_id:
                return partner
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Return number of rows."""
        if parent.isValid():
            return 0
        return len(self._data)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Return number of columns."""
        if parent.isValid():
            return 0
        return len(self.COLUMNS)

    def _format_deadline(self, partnership: Partnership) -> str:
        """Format deadline for display."""
        if partnership.is_rolling:
            return "Rolling"
        if not partnership.deadline:
            return "--"

        from datetime import datetime

        now = datetime.now()
        diff = partnership.deadline - now

        if diff.days < 0:
            return "Passed"
        elif diff.days == 0:
            return "Today!"
        elif diff.days <= 7:
            return f"{diff.days}d left"
        elif diff.days <= 30:
            weeks = diff.days // 7
            return f"{weeks}w left"
        else:
            return partnership.deadline.strftime("%b %d, %Y")

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return data for the given index and role."""
        if not index.isValid() or not (0 <= index.row() < len(self._data)):
            return None

        partnership = self._data[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return partnership.name
            elif col == 1:
                return partnership.organization
            elif col == 2:
                return partnership.type.replace("_", " ").title() if partnership.type else ""
            elif col == 3:
                return self._format_deadline(partnership)
            elif col == 4:
                return partnership.status.title() if partnership.status else ""
            elif col == 5:
                return f"{partnership.relevance_score:.0%}"

        elif role == Qt.ItemDataRole.UserRole:
            return partnership.id

        elif role == Qt.ItemDataRole.ToolTipRole:
            if col == 0 and partnership.description:
                return partnership.description[:200] + "..." if len(partnership.description) > 200 else partnership.description
            if col == 3 and partnership.deadline:
                return partnership.deadline.strftime("%B %d, %Y at %H:%M")

        elif role == Qt.ItemDataRole.ForegroundRole:
            if col == 3 and partnership.deadline:
                from datetime import datetime

                from PySide6.QtGui import QColor

                now = datetime.now()
                diff = partnership.deadline - now

                if diff.days < 0:
                    return QColor(128, 128, 128)  # Gray for passed
                elif diff.days <= 7:
                    return QColor(200, 0, 0)  # Red for urgent
                elif diff.days <= 14:
                    return QColor(200, 100, 0)  # Orange for soon

        elif role == Qt.ItemDataRole.BackgroundRole:
            if col == 4:
                from PySide6.QtGui import QColor

                status_colors = {
                    "new": QColor(240, 240, 240),
                    "researched": QColor(230, 230, 255),
                    "applied": QColor(255, 255, 200),
                    "active": QColor(200, 255, 200),
                    "completed": QColor(220, 220, 220),
                }
                return status_colors.get(partnership.status)

        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        """Return header data."""
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if 0 <= section < len(self.COLUMNS):
                return self.COLUMNS[section]
        return None

    def sort(self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder) -> None:
        """Sort the model by column."""
        self.beginResetModel()

        reverse = order == Qt.SortOrder.DescendingOrder

        if column == 0:
            self._data.sort(key=lambda x: x.name.lower(), reverse=reverse)
        elif column == 1:
            self._data.sort(key=lambda x: x.organization.lower(), reverse=reverse)
        elif column == 2:
            self._data.sort(key=lambda x: (x.type or "").lower(), reverse=reverse)
        elif column == 3:
            # Sort by deadline, nulls last
            self._data.sort(
                key=lambda x: (x.deadline is None, x.deadline or ""),
                reverse=reverse,
            )
        elif column == 4:
            self._data.sort(key=lambda x: (x.status or "").lower(), reverse=reverse)
        elif column == 5:
            self._data.sort(key=lambda x: x.relevance_score, reverse=reverse)

        self.endResetModel()
