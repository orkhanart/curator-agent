"""Pill toggle button components for filter selections.

Design System Reference: tasks/prd-ui-redesign.md
"""

from typing import List, Optional

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
    QSizePolicy,
)

from curator_agent.ui.layouts.flow_layout import FlowLayout
from curator_agent.ui.styles.colors import (
    ACCENT_PRIMARY,
    ACCENT_HOVER,
    BG_SECONDARY,
    BG_TERTIARY,
    BG_HOVER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_TERTIARY,
    BORDER_DEFAULT,
)
from curator_agent.ui.styles.spacing import RADIUS_FULL, SPACE_SM


class PillToggleButton(QPushButton):
    """A pill-shaped toggle button for filter selections.

    Features:
    - Checkable (toggle) state
    - Optional count badge
    - Pill shape with smooth transitions
    - Fixed minimum width to prevent text clipping

    Example:
        pill = PillToggleButton("Residencies", count=12)
        pill.toggled.connect(on_filter_changed)
    """

    # Padding: 6px vertical, 12px horizontal on each side
    _PADDING_H = 12
    _PADDING_V = 6
    _MIN_WIDTH = 40  # Absolute minimum

    def __init__(
        self,
        text: str,
        count: Optional[int] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._text = text
        self._count = count

        self.setCheckable(True)
        self.setChecked(False)
        self._update_display()
        self._apply_style()

        # Ensure button doesn't shrink below text width
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def _update_display(self) -> None:
        """Update button text with optional count."""
        if self._count is not None and self._count > 0:
            self.setText(f"{self._text}  {self._count}")
        else:
            self.setText(self._text)

    def _apply_style(self) -> None:
        """Apply styling based on state."""
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {BG_SECONDARY};
                color: {TEXT_SECONDARY};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: {RADIUS_FULL}px;
                padding: {self._PADDING_V}px {self._PADDING_H}px;
                font-weight: 500;
                font-size: 12px;
                min-width: {self._MIN_WIDTH}px;
            }}
            QPushButton:hover {{
                background-color: {BG_HOVER};
                color: {TEXT_PRIMARY};
            }}
            QPushButton:checked {{
                background-color: {ACCENT_PRIMARY};
                color: {TEXT_PRIMARY};
                border-color: {ACCENT_PRIMARY};
            }}
            QPushButton:checked:hover {{
                background-color: {ACCENT_HOVER};
            }}
        """)

    def sizeHint(self) -> QSize:
        """Return the preferred size based on text width."""
        fm = self.fontMetrics()
        text_width = fm.horizontalAdvance(self.text())
        text_height = fm.height()

        # Add padding and border
        width = text_width + (self._PADDING_H * 2) + 4  # 4 for border
        height = text_height + (self._PADDING_V * 2) + 4

        return QSize(max(width, self._MIN_WIDTH), height)

    def minimumSizeHint(self) -> QSize:
        """Return the minimum size (same as sizeHint for pills)."""
        return self.sizeHint()

    def set_count(self, count: int) -> None:
        """Update the count badge."""
        self._count = count
        self._update_display()

    @property
    def count(self) -> Optional[int]:
        """Get current count."""
        return self._count


class PillButtonGroup(QWidget):
    """A group of mutually exclusive or multi-select pill buttons.

    Args:
        options: List of (value, label) tuples or just labels
        exclusive: If True, only one can be selected (radio behavior)
        allow_empty: If True, all can be deselected (only for non-exclusive)

    Signals:
        selection_changed: Emitted when selection changes
            - For exclusive: emits single value str
            - For non-exclusive: emits list of values

    Example:
        group = PillButtonGroup(
            options=["All", "Residencies", "Grants", "Festivals"],
            exclusive=True,
        )
        group.selection_changed.connect(on_type_changed)
    """

    selection_changed = Signal(object)  # str or list depending on mode

    def __init__(
        self,
        options: List,
        exclusive: bool = True,
        allow_empty: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._exclusive = exclusive
        self._allow_empty = allow_empty
        self._buttons: dict = {}  # value -> button

        self._setup_ui(options)

    def _setup_ui(self, options: List) -> None:
        """Set up the button layout using FlowLayout for wrapping."""
        layout = FlowLayout(self, spacing_h=SPACE_SM, spacing_v=SPACE_SM)
        layout.setContentsMargins(0, 0, 0, 0)

        if self._exclusive:
            self._button_group = QButtonGroup(self)
            self._button_group.setExclusive(True)
            self._button_group.buttonClicked.connect(self._on_button_clicked)

        for opt in options:
            # Handle both (value, label) tuples and plain strings
            if isinstance(opt, tuple):
                value, label = opt
            else:
                value = opt
                label = opt

            btn = PillToggleButton(str(label))
            self._buttons[value] = btn

            if self._exclusive:
                self._button_group.addButton(btn)
            else:
                btn.toggled.connect(self._on_multi_toggle)

            layout.addWidget(btn)

        # Select first option by default for exclusive mode
        if self._exclusive and self._buttons:
            first_btn = list(self._buttons.values())[0]
            first_btn.setChecked(True)

    def _on_button_clicked(self, button: QPushButton) -> None:
        """Handle exclusive button selection."""
        for value, btn in self._buttons.items():
            if btn == button:
                self.selection_changed.emit(value)
                break

    def _on_multi_toggle(self, checked: bool) -> None:
        """Handle multi-select toggle."""
        selected = self.get_selected()

        # Prevent empty selection if not allowed
        if not self._allow_empty and not selected:
            # Re-check the button that was just unchecked
            sender = self.sender()
            if sender:
                sender.setChecked(True)
            return

        self.selection_changed.emit(selected)

    def get_selected(self):
        """Get currently selected value(s).

        Returns:
            str for exclusive mode, list for non-exclusive
        """
        if self._exclusive:
            for value, btn in self._buttons.items():
                if btn.isChecked():
                    return value
            return None
        else:
            return [v for v, btn in self._buttons.items() if btn.isChecked()]

    def set_selected(self, values) -> None:
        """Set selected value(s).

        Args:
            values: Single value for exclusive, list for non-exclusive
        """
        if self._exclusive:
            if values in self._buttons:
                self._buttons[values].setChecked(True)
        else:
            for value, btn in self._buttons.items():
                btn.setChecked(value in values)

    def set_count(self, value, count: int) -> None:
        """Update count for a specific button.

        Args:
            value: The button value
            count: Count to display
        """
        if value in self._buttons:
            self._buttons[value].set_count(count)

    def update_options(self, options: List) -> None:
        """Update the options dynamically.

        Clears existing buttons and creates new ones from options list.

        Args:
            options: List of (value, label) tuples or just labels
        """
        # Clear existing buttons
        layout = self.layout()

        # Remove all widgets
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Clear buttons dict
        self._buttons.clear()

        # Recreate button group if exclusive
        if self._exclusive:
            self._button_group = QButtonGroup(self)
            self._button_group.setExclusive(True)
            self._button_group.buttonClicked.connect(self._on_button_clicked)

        # Create new buttons
        for opt in options:
            if isinstance(opt, tuple):
                value, label = opt
            else:
                value = opt
                label = opt

            btn = PillToggleButton(str(label))
            self._buttons[value] = btn

            if self._exclusive:
                self._button_group.addButton(btn)
            else:
                btn.toggled.connect(self._on_multi_toggle)

            layout.addWidget(btn)

        # Select first option by default for exclusive mode
        if self._exclusive and self._buttons:
            first_btn = list(self._buttons.values())[0]
            first_btn.setChecked(True)


class FilterPillGroup(QWidget):
    """A labeled group of pill buttons for filter panels.

    Combines a header label with a PillButtonGroup.

    Example:
        group = FilterPillGroup(
            label="Type",
            options=["All", "Residencies", "Grants"],
        )
    """

    selection_changed = Signal(object)

    def __init__(
        self,
        label: str,
        options: List,
        exclusive: bool = True,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._label = label

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)

        # Label
        label_widget = QLabel(label)
        label_widget.setStyleSheet(f"""
            QLabel {{
                color: {TEXT_TERTIARY};
                font-size: 11px;
                font-weight: 500;
                min-width: 60px;
            }}
        """)
        layout.addWidget(label_widget)

        # Pill group
        self._pill_group = PillButtonGroup(options, exclusive=exclusive)
        self._pill_group.selection_changed.connect(self.selection_changed.emit)
        layout.addWidget(self._pill_group)

    def get_selected(self):
        """Get selected value(s)."""
        return self._pill_group.get_selected()

    def set_selected(self, values) -> None:
        """Set selected value(s)."""
        self._pill_group.set_selected(values)

    def set_count(self, value, count: int) -> None:
        """Update count for a button."""
        self._pill_group.set_count(value, count)
