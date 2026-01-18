"""Table model for Contact entities."""

from typing import Any, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from curator_agent.core.models import Contact


class ContactTableModel(QAbstractTableModel):
    """Table model for displaying contacts."""

    COLUMNS = ["Name", "Role", "Organization", "Location", "Last Contact", "Status"]

    def __init__(self, contacts: Optional[list[Contact]] = None) -> None:
        super().__init__()
        self._data: list[Contact] = contacts or []

    def set_data(self, contacts: list[Contact]) -> None:
        """Update the model data."""
        self.beginResetModel()
        self._data = contacts
        self.endResetModel()

    def get_contact(self, row: int) -> Optional[Contact]:
        """Get contact at row."""
        if 0 <= row < len(self._data):
            return self._data[row]
        return None

    def get_contact_by_id(self, contact_id: int) -> Optional[Contact]:
        """Get contact by ID."""
        for contact in self._data:
            if contact.id == contact_id:
                return contact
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

    def _format_last_contact(self, contact: Contact) -> str:
        """Format last contact date for display."""
        if not contact.last_contact:
            return "Never"

        from datetime import datetime

        now = datetime.now()
        diff = now - contact.last_contact

        if diff.days == 0:
            return "Today"
        elif diff.days == 1:
            return "Yesterday"
        elif diff.days < 7:
            return f"{diff.days} days ago"
        elif diff.days < 30:
            weeks = diff.days // 7
            return f"{weeks} week{'s' if weeks > 1 else ''} ago"
        elif diff.days < 365:
            months = diff.days // 30
            return f"{months} month{'s' if months > 1 else ''} ago"
        else:
            return contact.last_contact.strftime("%b %Y")

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return data for the given index and role."""
        if not index.isValid() or not (0 <= index.row() < len(self._data)):
            return None

        contact = self._data[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return contact.name
            elif col == 1:
                return contact.role.replace("_", " ").title() if contact.role else ""
            elif col == 2:
                if contact.institution:
                    return contact.institution.name
                return contact.organization_name or ""
            elif col == 3:
                return contact.location or ""
            elif col == 4:
                return self._format_last_contact(contact)
            elif col == 5:
                return contact.status.title() if contact.status else ""

        elif role == Qt.ItemDataRole.UserRole:
            return contact.id

        elif role == Qt.ItemDataRole.ToolTipRole:
            if col == 0 and contact.bio:
                return contact.bio[:200] + "..." if len(contact.bio) > 200 else contact.bio
            if col == 2 and contact.email:
                return contact.email

        elif role == Qt.ItemDataRole.ForegroundRole:
            if col == 5:
                from PySide6.QtGui import QColor

                status_colors = {
                    "new": QColor(128, 128, 128),
                    "researched": QColor(100, 100, 200),
                    "contacted": QColor(200, 150, 0),
                    "met": QColor(0, 150, 0),
                    "ongoing": QColor(0, 100, 200),
                }
                return status_colors.get(contact.status, QColor(0, 0, 0))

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
            self._data.sort(key=lambda x: (x.role or "").lower(), reverse=reverse)
        elif column == 2:
            self._data.sort(
                key=lambda x: (x.institution.name if x.institution else x.organization_name or "").lower(),
                reverse=reverse,
            )
        elif column == 3:
            self._data.sort(key=lambda x: (x.location or "").lower(), reverse=reverse)
        elif column == 4:
            # Sort by last contact, nulls last
            self._data.sort(
                key=lambda x: (x.last_contact is None, x.last_contact or ""),
                reverse=reverse,
            )
        elif column == 5:
            self._data.sort(key=lambda x: (x.status or "").lower(), reverse=reverse)

        self.endResetModel()
