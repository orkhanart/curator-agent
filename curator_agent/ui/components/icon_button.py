"""Icon button component for actions.

Design System Reference: tasks/prd-ui-redesign.md
"""

from typing import Optional

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QPushButton, QWidget

from curator_agent.ui.styles.colors import (
    ACCENT_PRIMARY,
    ACCENT_HOVER,
    ACCENT_PRESSED,
    BG_SECONDARY,
    BG_HOVER,
    BG_TERTIARY,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    BORDER_DEFAULT,
    BORDER_HOVER,
    ERROR,
    ERROR_BG,
)
from curator_agent.ui.styles.spacing import RADIUS_SM, SPACE_SM, ICON_SM, ICON_MD


class IconButton(QPushButton):
    """A styled button with optional icon.

    Variants:
    - primary: Blue background, white text (main actions)
    - secondary: Dark background, border (secondary actions)
    - ghost: Transparent background (subtle actions)
    - destructive: Red styling (dangerous actions)

    Sizes:
    - sm: 28px height
    - md: 36px height (default)
    - lg: 44px height

    Example:
        btn = IconButton("★ Track", variant="primary")
        btn = IconButton("✕", variant="ghost", size="sm")
    """

    SIZES = {
        "sm": {"height": 28, "padding": "4px 10px", "font_size": 12, "icon_size": ICON_SM},
        "md": {"height": 36, "padding": "8px 16px", "font_size": 14, "icon_size": ICON_MD},
        "lg": {"height": 44, "padding": "10px 20px", "font_size": 14, "icon_size": ICON_MD},
    }

    def __init__(
        self,
        text: str = "",
        variant: str = "secondary",
        size: str | int = "md",
        icon_only: bool = False,
        icon_char: Optional[str] = None,
        tooltip: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        # Support icon_char as alias for text (backwards compat)
        if icon_char is not None:
            text = icon_char
            icon_only = True

        super().__init__(text, parent)
        self._variant = variant

        # Convert integer size to string size
        if isinstance(size, int):
            if size <= 28:
                self._size = "sm"
            elif size >= 44:
                self._size = "lg"
            else:
                self._size = "md"
        else:
            self._size = size

        self._icon_only = icon_only

        if tooltip:
            self.setToolTip(tooltip)

        self._apply_style()

    def _apply_style(self) -> None:
        """Apply styling based on variant and size."""
        size_config = self.SIZES.get(self._size, self.SIZES["md"])
        height = size_config["height"]
        padding = size_config["padding"]
        font_size = size_config["font_size"]

        if self._icon_only:
            # Square button for icon-only
            self.setFixedSize(height, height)
            padding = "0px"

        # Get variant-specific styles
        styles = self._get_variant_styles()

        self.setStyleSheet(f"""
            QPushButton {{
                {styles['default']}
                border-radius: {RADIUS_SM}px;
                padding: {padding};
                font-weight: 500;
                font-size: {font_size}px;
                min-height: {height}px;
            }}
            QPushButton:hover {{
                {styles['hover']}
            }}
            QPushButton:pressed {{
                {styles['pressed']}
            }}
            QPushButton:disabled {{
                {styles['disabled']}
            }}
        """)

    def _get_variant_styles(self) -> dict:
        """Get CSS styles for the current variant."""
        if self._variant == "primary":
            return {
                "default": f"""
                    background-color: {ACCENT_PRIMARY};
                    color: {TEXT_PRIMARY};
                    border: none;
                """,
                "hover": f"""
                    background-color: {ACCENT_HOVER};
                """,
                "pressed": f"""
                    background-color: {ACCENT_PRESSED};
                """,
                "disabled": f"""
                    background-color: {BG_TERTIARY};
                    color: {TEXT_SECONDARY};
                """,
            }

        elif self._variant == "secondary":
            return {
                "default": f"""
                    background-color: {BG_SECONDARY};
                    color: {TEXT_PRIMARY};
                    border: 1px solid {BORDER_DEFAULT};
                """,
                "hover": f"""
                    background-color: {BG_HOVER};
                    border-color: {BORDER_HOVER};
                """,
                "pressed": f"""
                    background-color: {BG_TERTIARY};
                """,
                "disabled": f"""
                    background-color: {BG_SECONDARY};
                    color: {TEXT_SECONDARY};
                    border-color: {BG_TERTIARY};
                """,
            }

        elif self._variant == "ghost":
            return {
                "default": f"""
                    background-color: transparent;
                    color: {TEXT_SECONDARY};
                    border: none;
                """,
                "hover": f"""
                    background-color: {BG_HOVER};
                    color: {TEXT_PRIMARY};
                """,
                "pressed": f"""
                    background-color: {BG_TERTIARY};
                """,
                "disabled": f"""
                    color: {TEXT_SECONDARY};
                    opacity: 0.5;
                """,
            }

        elif self._variant == "destructive":
            return {
                "default": f"""
                    background-color: transparent;
                    color: {ERROR};
                    border: 1px solid {ERROR};
                """,
                "hover": f"""
                    background-color: {ERROR_BG};
                """,
                "pressed": f"""
                    background-color: {ERROR};
                    color: {TEXT_PRIMARY};
                """,
                "disabled": f"""
                    color: {TEXT_SECONDARY};
                    border-color: {TEXT_SECONDARY};
                """,
            }

        # Default to secondary
        return self._get_variant_styles_for("secondary")

    def set_variant(self, variant: str) -> None:
        """Change the button variant."""
        self._variant = variant
        self._apply_style()


class ActionButton(IconButton):
    """Pre-configured action buttons for common actions."""

    @classmethod
    def track(cls, parent: Optional[QWidget] = None) -> "ActionButton":
        """Create a Track action button."""
        btn = cls("★ Track", variant="primary", parent=parent)
        return btn

    @classmethod
    def open_url(cls, parent: Optional[QWidget] = None) -> "ActionButton":
        """Create an Open URL action button."""
        btn = cls("Open URL ↗", variant="secondary", parent=parent)
        return btn

    @classmethod
    def dismiss(cls, parent: Optional[QWidget] = None) -> "ActionButton":
        """Create a Dismiss action button."""
        btn = cls("✕ Dismiss", variant="ghost", parent=parent)
        return btn

    @classmethod
    def delete(cls, parent: Optional[QWidget] = None) -> "ActionButton":
        """Create a Delete action button."""
        btn = cls("Delete", variant="destructive", parent=parent)
        return btn

    @classmethod
    def refresh(cls, parent: Optional[QWidget] = None) -> "ActionButton":
        """Create a Refresh action button."""
        btn = cls("↻ Refresh", variant="ghost", parent=parent)
        return btn
