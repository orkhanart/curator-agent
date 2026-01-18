"""Table model for Event entities."""

from typing import Any, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from curator_agent.core.models import Event


class EventTableModel(QAbstractTableModel):
    """Table model for displaying events."""

    COLUMNS = ["Name", "Type", "Dates", "Location", "Open Call", "Relevance"]

    def __init__(self, events: Optional[list[Event]] = None) -> None:
        super().__init__()
        self._data: list[Event] = events or []

    def set_data(self, events: list[Event]) -> None:
        """Update the model data."""
        self.beginResetModel()
        self._data = events
        self.endResetModel()

    def get_event(self, row: int) -> Optional[Event]:
        """Get event at row."""
        if 0 <= row < len(self._data):
            return self._data[row]
        return None

    def get_event_by_id(self, event_id: int) -> Optional[Event]:
        """Get event by ID."""
        for evt in self._data:
            if evt.id == event_id:
                return evt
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

    def _format_dates(self, event: Event) -> str:
        """Format event dates for display."""
        if not event.start_date:
            return "TBD"

        start = event.start_date.strftime("%b %d, %Y")
        if event.end_date:
            if event.start_date.year == event.end_date.year:
                if event.start_date.month == event.end_date.month:
                    return f"{event.start_date.strftime('%b %d')} - {event.end_date.strftime('%d, %Y')}"
                return f"{event.start_date.strftime('%b %d')} - {event.end_date.strftime('%b %d, %Y')}"
            return f"{start} - {event.end_date.strftime('%b %d, %Y')}"
        return start

    def _format_location(self, event: Event) -> str:
        """Format event location for display."""
        parts = []
        if event.city:
            parts.append(event.city)
        if event.country:
            parts.append(event.country)
        return ", ".join(parts) if parts else ""

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return data for the given index and role."""
        if not index.isValid() or not (0 <= index.row() < len(self._data)):
            return None

        event = self._data[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                name = event.name
                if event.edition:
                    name += f" ({event.edition})"
                return name
            elif col == 1:
                return event.type.replace("_", " ").title() if event.type else ""
            elif col == 2:
                return self._format_dates(event)
            elif col == 3:
                return self._format_location(event)
            elif col == 4:
                if event.has_open_call:
                    if event.open_call_deadline:
                        return f"Yes - {event.open_call_deadline.strftime('%b %d')}"
                    return "Yes"
                return "No"
            elif col == 5:
                return f"{event.relevance_score:.0%}"

        elif role == Qt.ItemDataRole.UserRole:
            return event.id

        elif role == Qt.ItemDataRole.ToolTipRole:
            if col == 0 and event.theme:
                return f"Theme: {event.theme}"
            if col == 4 and event.has_open_call and event.open_call_deadline:
                return f"Deadline: {event.open_call_deadline.strftime('%B %d, %Y')}"

        elif role == Qt.ItemDataRole.ForegroundRole:
            if col == 4 and event.has_open_call:
                from PySide6.QtGui import QColor
                return QColor(0, 128, 0)  # Green for active open calls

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
            self._data.sort(key=lambda x: (x.type or "").lower(), reverse=reverse)
        elif column == 2:
            # Sort by start date, nulls last
            self._data.sort(
                key=lambda x: (x.start_date is None, x.start_date or ""),
                reverse=reverse,
            )
        elif column == 3:
            self._data.sort(key=lambda x: (x.country or "").lower(), reverse=reverse)
        elif column == 4:
            self._data.sort(key=lambda x: x.has_open_call, reverse=reverse)
        elif column == 5:
            self._data.sort(key=lambda x: x.relevance_score, reverse=reverse)

        self.endResetModel()
