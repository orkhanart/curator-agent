"""PySide6 Application setup."""

import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication, QStyleFactory

from curator_agent.config import get_config
from curator_agent.ui.styles import apply_theme, THEMES, DEFAULT_THEME


class CuratorApp(QApplication):
    """Main Qt Application for Curator Agent."""

    def __init__(self, argv: Optional[list] = None, theme: Optional[str] = None):
        if argv is None:
            argv = sys.argv

        super().__init__(argv)

        self.setApplicationName("Curator Agent")
        self.setApplicationDisplayName("Curator Agent")
        self.setOrganizationName("OMA")
        self.setOrganizationDomain("orkhan.art")

        # Configure style
        self._setup_style(theme)

    def _setup_style(self, theme_override: Optional[str] = None) -> None:
        """Configure application style and theme."""
        config = get_config()

        # Use Fusion style as base (works best with stylesheets)
        self.setStyle(QStyleFactory.create("Fusion"))

        # Determine theme - use dark_modern by default
        theme = theme_override or getattr(config.ui, 'theme', None) or DEFAULT_THEME

        # Apply theme using new system
        if theme in THEMES:
            apply_theme(self, theme)
        elif theme == "dark":
            self._apply_dark_theme()
        elif theme == "light":
            self._apply_light_theme()
        else:
            # Default to dark_modern
            apply_theme(self, DEFAULT_THEME)

    def set_theme(self, theme: str) -> None:
        """Change theme at runtime."""
        if theme in THEMES:
            apply_theme(self, theme)
        elif theme == "dark":
            self._apply_dark_theme()
        elif theme == "light":
            self._apply_light_theme()
        else:
            # Reset to system
            self.setStyleSheet("")
            self.setPalette(self.style().standardPalette())

    def _apply_dark_theme(self) -> None:
        """Apply dark theme palette."""
        # Try pyqtdarktheme first
        try:
            import qdarktheme
            qdarktheme.setup_theme("dark")
            return
        except ImportError:
            pass

        # Fallback to manual palette
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(45, 45, 45))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(208, 208, 208))
        palette.setColor(QPalette.ColorRole.Base, QColor(35, 35, 35))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(45, 45, 45))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(45, 45, 45))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor(208, 208, 208))
        palette.setColor(QPalette.ColorRole.Text, QColor(208, 208, 208))
        palette.setColor(QPalette.ColorRole.Button, QColor(45, 45, 45))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(208, 208, 208))
        palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
        palette.setColor(QPalette.ColorRole.Link, QColor(42, 130, 218))
        palette.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor(35, 35, 35))
        self.setPalette(palette)

    def _apply_light_theme(self) -> None:
        """Apply light theme palette."""
        try:
            import qdarktheme
            qdarktheme.setup_theme("light")
            return
        except ImportError:
            pass

        # Use default system palette
        self.setPalette(self.style().standardPalette())


def create_app(argv: Optional[list] = None, theme: Optional[str] = None) -> CuratorApp:
    """Create and configure the application.

    Args:
        argv: Command line arguments
        theme: Theme to apply (system, macos, aqua, dark, light)

    Returns:
        Configured CuratorApp instance
    """
    # Enable High DPI scaling
    if hasattr(Qt.ApplicationAttribute, "AA_EnableHighDpiScaling"):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    if hasattr(Qt.ApplicationAttribute, "AA_UseHighDpiPixmaps"):
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    return CuratorApp(argv, theme=theme)
