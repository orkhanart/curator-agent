"""Table model for Institution entities."""

from typing import Any, Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from curator_agent.core.models import Institution


class InstitutionTableModel(QAbstractTableModel):
    """Table model for displaying institutions."""

    COLUMNS = ["Name", "Type", "City", "Country", "Relevance", "Status"]

    def __init__(self, institutions: Optional[list[Institution]] = None) -> None:
        super().__init__()
        self._data: list[Institution] = institutions or []

    def set_data(self, institutions: list[Institution]) -> None:
        """Update the model data."""
        self.beginResetModel()
        self._data = institutions
        self.endResetModel()

    def get_institution(self, row: int) -> Optional[Institution]:
        """Get institution at row."""
        if 0 <= row < len(self._data):
            return self._data[row]
        return None

    def get_institution_by_id(self, institution_id: int) -> Optional[Institution]:
        """Get institution by ID."""
        for inst in self._data:
            if inst.id == institution_id:
                return inst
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

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return data for the given index and role."""
        if not index.isValid() or not (0 <= index.row() < len(self._data)):
            return None

        institution = self._data[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return institution.name
            elif col == 1:
                return institution.type.replace("_", " ").title() if institution.type else ""
            elif col == 2:
                return institution.city or ""
            elif col == 3:
                return institution.country or ""
            elif col == 4:
                return f"{institution.relevance_score:.0%}"
            elif col == 5:
                return institution.status.title() if institution.status else ""

        elif role == Qt.ItemDataRole.UserRole:
            # Return institution ID for selection handling
            return institution.id

        elif role == Qt.ItemDataRole.ToolTipRole:
            if col == 0 and institution.description:
                return institution.description[:200] + "..." if len(institution.description) > 200 else institution.description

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
            self._data.sort(key=lambda x: (x.city or "").lower(), reverse=reverse)
        elif column == 3:
            self._data.sort(key=lambda x: (x.country or "").lower(), reverse=reverse)
        elif column == 4:
            self._data.sort(key=lambda x: x.relevance_score, reverse=reverse)
        elif column == 5:
            self._data.sort(key=lambda x: (x.status or "").lower(), reverse=reverse)

        self.endResetModel()
