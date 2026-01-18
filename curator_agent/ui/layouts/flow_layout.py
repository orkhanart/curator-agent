"""Flow layout that wraps widgets to the next line when space runs out.

Based on the Qt FlowLayout example, adapted for PySide6.
"""

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QLayoutItem, QSizePolicy, QWidget


class FlowLayout(QLayout):
    """A layout that arranges widgets in a flow, wrapping to the next line.

    Similar to CSS flexbox with wrap. Useful for pill buttons, tags, etc.

    Example:
        layout = FlowLayout(spacing_h=8, spacing_v=8)
        layout.addWidget(pill1)
        layout.addWidget(pill2)
        layout.addWidget(pill3)  # Will wrap if doesn't fit
    """

    def __init__(
        self,
        parent: QWidget = None,
        spacing_h: int = 8,
        spacing_v: int = 8,
    ) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._spacing_h = spacing_h
        self._spacing_v = spacing_v

    def addItem(self, item: QLayoutItem) -> None:
        """Add an item to the layout."""
        self._items.append(item)

    def count(self) -> int:
        """Return the number of items."""
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem:
        """Return the item at the given index."""
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem:
        """Remove and return the item at the given index."""
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        """Return the expanding directions."""
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        """Return True because height depends on width."""
        return True

    def heightForWidth(self, width: int) -> int:
        """Return the height for the given width."""
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        """Set the geometry of the layout."""
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        """Return the preferred size."""
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        """Return the minimum size."""
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())

        margins = self.contentsMargins()
        size += QSize(
            margins.left() + margins.right(),
            margins.top() + margins.bottom()
        )
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        """Perform the layout calculation.

        Args:
            rect: The available rectangle
            test_only: If True, just calculate height without moving widgets

        Returns:
            The height used
        """
        margins = self.contentsMargins()
        effective_rect = rect.adjusted(
            margins.left(), margins.top(),
            -margins.right(), -margins.bottom()
        )

        x = effective_rect.x()
        y = effective_rect.y()
        line_height = 0

        for item in self._items:
            widget = item.widget()
            if widget is None:
                continue

            space_x = self._spacing_h
            space_y = self._spacing_v

            item_size = item.sizeHint()

            # Check if item fits on current line
            next_x = x + item_size.width() + space_x

            if next_x - space_x > effective_rect.right() and line_height > 0:
                # Wrap to next line
                x = effective_rect.x()
                y = y + line_height + space_y
                next_x = x + item_size.width() + space_x
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), item_size))

            x = next_x
            line_height = max(line_height, item_size.height())

        return y + line_height - rect.y() + margins.bottom()
