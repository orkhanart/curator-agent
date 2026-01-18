"""Badge components for urgency and type indicators.

Design System Reference: tasks/prd-ui-redesign.md
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from curator_agent.ui.styles.colors import (
    get_urgency_color,
    get_urgency_bg_color,
    get_type_color,
    get_type_bg_color,
    TEXT_TERTIARY,
    BG_TERTIARY,
)
from curator_agent.ui.styles.spacing import RADIUS_FULL


class UrgencyBadge(QLabel):
    """Badge showing deadline urgency level.

    Displays urgency levels: CRITICAL, URGENT, UPCOMING, TRACKED

    Example:
        badge = UrgencyBadge("CRITICAL")
        # Creates a red pill-shaped badge
    """

    def __init__(
        self,
        urgency: str = "NONE",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._urgency = urgency
        self._setup_style()
        self.set_urgency(urgency)

    def _setup_style(self) -> None:
        """Apply base styling."""
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setContentsMargins(12, 4, 12, 4)

    def set_urgency(self, urgency: str) -> None:
        """Update the urgency level.

        Args:
            urgency: One of CRITICAL, URGENT, UPCOMING, TRACKED, PASSED, NONE
        """
        self._urgency = urgency.upper()
        color = get_urgency_color(self._urgency)
        bg_color = get_urgency_bg_color(self._urgency)

        self.setText(self._urgency)
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg_color};
                color: {color};
                border-radius: {RADIUS_FULL}px;
                padding: 4px 12px;
                font-weight: 500;
                font-size: 11px;
            }}
        """)

    @property
    def urgency(self) -> str:
        """Get current urgency level."""
        return self._urgency


class UrgencyDot(QLabel):
    """Small colored dot indicating deadline urgency.

    Used in table rows for compact urgency display.
    8px diameter dot with appropriate color.
    """

    DOT_SIZE = 8

    def __init__(
        self,
        urgency: str = "NONE",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._urgency = urgency
        self.setFixedSize(self.DOT_SIZE, self.DOT_SIZE)
        self.set_urgency(urgency)

    def set_urgency(self, urgency: str) -> None:
        """Update the urgency level."""
        self._urgency = urgency.upper()
        color = get_urgency_color(self._urgency)

        self.setStyleSheet(f"""
            QLabel {{
                background-color: {color};
                border-radius: {self.DOT_SIZE // 2}px;
                min-width: {self.DOT_SIZE}px;
                max-width: {self.DOT_SIZE}px;
                min-height: {self.DOT_SIZE}px;
                max-height: {self.DOT_SIZE}px;
            }}
        """)

    @property
    def urgency(self) -> str:
        """Get current urgency level."""
        return self._urgency


class TypeBadge(QLabel):
    """Badge showing opportunity type.

    Displays types: residency, grant, festival, exhibition, award, conference, etc.

    Example:
        badge = TypeBadge("residency")
        # Creates a purple pill-shaped badge
    """

    def __init__(
        self,
        opp_type: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._type = opp_type
        self._setup_style()
        self.set_type(opp_type)

    def _setup_style(self) -> None:
        """Apply base styling."""
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setContentsMargins(12, 4, 12, 4)

    def set_type(self, opp_type: str) -> None:
        """Update the opportunity type.

        Args:
            opp_type: Type like residency, grant, festival, etc.
        """
        self._type = opp_type.lower()
        color = get_type_color(self._type)
        bg_color = get_type_bg_color(self._type)

        # Capitalize for display
        display_text = self._type.replace("_", " ").title()
        self.setText(display_text)

        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg_color};
                color: {color};
                border-radius: {RADIUS_FULL}px;
                padding: 4px 12px;
                font-weight: 500;
                font-size: 11px;
            }}
        """)

    @property
    def type(self) -> str:
        """Get current type."""
        return self._type


class CountBadge(QLabel):
    """Small badge showing a count number.

    Used to show counts on filter pills.
    """

    def __init__(
        self,
        count: int = 0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._count = count
        self._setup_style()
        self.set_count(count)

    def _setup_style(self) -> None:
        """Apply base styling."""
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {BG_TERTIARY};
                color: {TEXT_TERTIARY};
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 10px;
                font-weight: 500;
                min-width: 16px;
            }}
        """)

    def set_count(self, count: int) -> None:
        """Update the count value."""
        self._count = count
        self.setText(str(count))
        self.setVisible(count > 0)

    @property
    def count(self) -> int:
        """Get current count."""
        return self._count
