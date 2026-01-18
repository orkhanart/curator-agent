"""Relevance progress bar component.

Design System Reference: tasks/prd-ui-redesign.md
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QWidget

from curator_agent.ui.styles.colors import (
    ACCENT_PRIMARY,
    BG_TERTIARY,
    TEXT_SECONDARY,
    TRACKED,
    UPCOMING,
    URGENT,
)
from curator_agent.ui.styles.spacing import RADIUS_SM, SPACE_SM


class RelevanceBar(QWidget):
    """A styled progress bar for displaying relevance scores.

    Features:
    - 0-100 value range
    - Color gradient based on value (low=red, medium=yellow, high=green)
    - Optional percentage label
    - Compact or full display modes

    Example:
        bar = RelevanceBar(value=85, show_label=True)
    """

    def __init__(
        self,
        value: int = 0,
        show_label: bool = True,
        compact: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._value = value
        self._show_label = show_label
        self._compact = compact

        self._setup_ui()
        self.set_value(value)

    def _setup_ui(self) -> None:
        """Set up the UI layout."""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)

        # Progress bar
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)

        if self._compact:
            self._bar.setFixedHeight(6)
            self._bar.setFixedWidth(60)
        else:
            self._bar.setFixedHeight(8)
            self._bar.setMinimumWidth(80)

        layout.addWidget(self._bar)

        # Percentage label
        if self._show_label:
            self._label = QLabel()
            self._label.setStyleSheet(f"""
                QLabel {{
                    color: {TEXT_SECONDARY};
                    font-size: 12px;
                    min-width: 36px;
                }}
            """)
            layout.addWidget(self._label)

        layout.addStretch()

    def set_value(self, value: int) -> None:
        """Update the relevance value (0-100)."""
        self._value = max(0, min(100, value))
        self._bar.setValue(self._value)

        if self._show_label:
            self._label.setText(f"{self._value}%")

        # Update color based on value
        color = self._get_color_for_value(self._value)
        self._apply_bar_style(color)

    def _get_color_for_value(self, value: int) -> str:
        """Get appropriate color for value."""
        if value >= 70:
            return TRACKED  # Green - high relevance
        elif value >= 40:
            return UPCOMING  # Yellow - medium relevance
        else:
            return URGENT  # Orange - low relevance

    def _apply_bar_style(self, color: str) -> None:
        """Apply styling to the progress bar."""
        self._bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {BG_TERTIARY};
                border: none;
                border-radius: {RADIUS_SM}px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: {RADIUS_SM}px;
            }}
        """)

    @property
    def value(self) -> int:
        """Get current value."""
        return self._value


class RelevanceIndicator(QWidget):
    """A compact inline relevance indicator with icon.

    Shows relevance as: 🎯 ████████░░ 85%

    Used in detail panels and metadata displays.
    """

    def __init__(
        self,
        value: int = 0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._value = value

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)

        # Icon/emoji
        self._icon = QLabel("🎯")
        layout.addWidget(self._icon)

        # Progress bar
        self._bar = RelevanceBar(value=value, show_label=True, compact=True)
        layout.addWidget(self._bar)

        layout.addStretch()

    def set_value(self, value: int) -> None:
        """Update the relevance value."""
        self._value = value
        self._bar.set_value(value)

    @property
    def value(self) -> int:
        """Get current value."""
        return self._value
