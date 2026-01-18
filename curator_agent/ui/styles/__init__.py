"""UI Styles and themes for Curator Agent."""

from pathlib import Path
from typing import Optional

# Style directory
STYLES_DIR = Path(__file__).parent

# Available themes
THEMES = {
    "system": None,  # Use system default
    "dark_modern": "dark_modern.qss",  # New modern dark theme (default)
    "macos": "legacy/macos.qss",  # Legacy macOS theme
    "aqua": "legacy/aqua.qss",  # Legacy aqua theme
    "dark": "pyqtdarktheme",  # Use pyqtdarktheme library
    "light": "pyqtdarktheme-light",
}

# Default theme
DEFAULT_THEME = "dark_modern"


def get_stylesheet(theme: str) -> Optional[str]:
    """Get stylesheet content for a theme.

    Args:
        theme: Theme name (system, macos, aqua, dark, light)

    Returns:
        Stylesheet content or None for system/special themes
    """
    if theme not in THEMES:
        return None

    theme_file = THEMES[theme]

    if theme_file is None:
        return None

    if theme_file.startswith("pyqtdarktheme"):
        # Special handling for pyqtdarktheme
        return None

    # Load QSS file
    qss_path = STYLES_DIR / theme_file
    if qss_path.exists():
        return qss_path.read_text(encoding="utf-8")

    return None


def apply_theme(app, theme: str = None) -> None:
    """Apply a theme to the application.

    Args:
        app: QApplication instance
        theme: Theme name (defaults to DEFAULT_THEME)
    """
    if theme is None:
        theme = DEFAULT_THEME

    if theme == "dark":
        try:
            import qdarktheme
            if hasattr(qdarktheme, 'setup_theme'):
                qdarktheme.setup_theme("dark")
            else:
                # Newer API uses load_stylesheet
                app.setStyleSheet(qdarktheme.load_stylesheet("dark"))
            return
        except (ImportError, AttributeError, Exception):
            # Fall back to dark_modern if qdarktheme not available
            theme = "dark_modern"

    elif theme == "light":
        try:
            import qdarktheme
            if hasattr(qdarktheme, 'setup_theme'):
                qdarktheme.setup_theme("light")
            else:
                app.setStyleSheet(qdarktheme.load_stylesheet("light"))
            return
        except (ImportError, AttributeError, Exception):
            # Fall back to system theme
            pass

    elif theme == "system":
        # Use native style
        return

    # Load QSS stylesheet
    stylesheet = get_stylesheet(theme)
    if stylesheet:
        app.setStyleSheet(stylesheet)


# Re-export style modules for convenience
from curator_agent.ui.styles.colors import (
    BG_PRIMARY,
    BG_SECONDARY,
    BG_TERTIARY,
    BG_HOVER,
    BG_SELECTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_TERTIARY,
    ACCENT_PRIMARY,
    CRITICAL,
    URGENT,
    UPCOMING,
    TRACKED,
    get_urgency_color,
    get_type_color,
)

from curator_agent.ui.styles.typography import (
    title_lg,
    title_md,
    title_sm,
    body,
    body_sm,
    caption,
    label,
)

from curator_agent.ui.styles.spacing import (
    SPACE_XS,
    SPACE_SM,
    SPACE_MD,
    SPACE_LG,
    SPACE_XL,
    RADIUS_SM,
    RADIUS_MD,
    RADIUS_LG,
    RADIUS_FULL,
    HEIGHT_TABLE_ROW,
)
