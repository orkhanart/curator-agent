"""Typography system for Curator Agent.

Design System Reference: tasks/prd-ui-redesign.md

Font Families:
- macOS: SF Pro Display (system default)
- Windows: Segoe UI
- Linux: Inter or system default

Font Scale:
- title-lg:  24px / 700 - Page titles
- title-md:  18px / 600 - Section headers
- title-sm:  14px / 600 - Card titles
- body:      14px / 400 - Body text
- body-sm:   12px / 400 - Secondary text
- caption:   11px / 400 - Metadata, timestamps
- label:     12px / 500 - Form labels
"""

import platform
from typing import Optional

from PySide6.QtGui import QFont, QFontDatabase


# =============================================================================
# FONT FAMILIES
# =============================================================================

def _get_system_font() -> str:
    """Get the appropriate system font for the current platform."""
    system = platform.system()
    if system == "Darwin":
        # macOS - SF Pro is not directly available, use system
        return ".AppleSystemUIFont"
    elif system == "Windows":
        return "Segoe UI"
    else:
        # Linux and others - try Inter, fall back to system
        if "Inter" in QFontDatabase.families():
            return "Inter"
        return "system-ui"


FONT_FAMILY_PRIMARY = _get_system_font()
FONT_FAMILY_MONO = "SF Mono" if platform.system() == "Darwin" else "Consolas"

# Fallback stack
FONT_STACK = f'"{FONT_FAMILY_PRIMARY}", "Inter", "Segoe UI", system-ui, sans-serif'
FONT_STACK_MONO = f'"{FONT_FAMILY_MONO}", "JetBrains Mono", "Fira Code", monospace'


# =============================================================================
# FONT SIZES (in pixels)
# =============================================================================

SIZE_TITLE_LG = 24
SIZE_TITLE_MD = 18
SIZE_TITLE_SM = 14
SIZE_BODY = 14
SIZE_BODY_SM = 12
SIZE_CAPTION = 11
SIZE_LABEL = 12


# =============================================================================
# FONT WEIGHTS
# =============================================================================

WEIGHT_REGULAR = QFont.Weight.Normal   # 400
WEIGHT_MEDIUM = QFont.Weight.Medium    # 500
WEIGHT_SEMIBOLD = QFont.Weight.DemiBold # 600
WEIGHT_BOLD = QFont.Weight.Bold        # 700


# =============================================================================
# LINE HEIGHTS (as multipliers)
# =============================================================================

LINE_HEIGHT_TIGHT = 1.2
LINE_HEIGHT_NORMAL = 1.5
LINE_HEIGHT_RELAXED = 1.75


# =============================================================================
# FONT FACTORY FUNCTIONS
# =============================================================================

def create_font(
    size: int = SIZE_BODY,
    weight: QFont.Weight = WEIGHT_REGULAR,
    family: Optional[str] = None,
    italic: bool = False,
) -> QFont:
    """Create a QFont with the specified properties.

    Args:
        size: Font size in pixels
        weight: Font weight (use WEIGHT_* constants)
        family: Font family name (defaults to system font)
        italic: Whether to use italic style

    Returns:
        Configured QFont instance
    """
    font = QFont(family or FONT_FAMILY_PRIMARY)
    font.setPixelSize(size)
    font.setWeight(weight)
    font.setItalic(italic)
    return font


def title_lg() -> QFont:
    """Large title font (24px bold) for page titles."""
    return create_font(SIZE_TITLE_LG, WEIGHT_BOLD)


def title_md() -> QFont:
    """Medium title font (18px semibold) for section headers."""
    return create_font(SIZE_TITLE_MD, WEIGHT_SEMIBOLD)


def title_sm() -> QFont:
    """Small title font (14px semibold) for card titles."""
    return create_font(SIZE_TITLE_SM, WEIGHT_SEMIBOLD)


def body() -> QFont:
    """Body text font (14px regular)."""
    return create_font(SIZE_BODY, WEIGHT_REGULAR)


def body_sm() -> QFont:
    """Small body text font (12px regular) for secondary text."""
    return create_font(SIZE_BODY_SM, WEIGHT_REGULAR)


def caption() -> QFont:
    """Caption font (11px regular) for metadata and timestamps."""
    return create_font(SIZE_CAPTION, WEIGHT_REGULAR)


def label() -> QFont:
    """Label font (12px medium) for form labels."""
    return create_font(SIZE_LABEL, WEIGHT_MEDIUM)


def mono() -> QFont:
    """Monospace font for code and technical content."""
    return create_font(SIZE_BODY, WEIGHT_REGULAR, FONT_FAMILY_MONO)


def mono_sm() -> QFont:
    """Small monospace font."""
    return create_font(SIZE_BODY_SM, WEIGHT_REGULAR, FONT_FAMILY_MONO)


# =============================================================================
# CSS/QSS HELPERS
# =============================================================================

def font_css(
    size: int = SIZE_BODY,
    weight: int = 400,
    family: Optional[str] = None,
) -> str:
    """Generate CSS font properties.

    Args:
        size: Font size in pixels
        weight: Font weight (100-900)
        family: Font family or defaults to system font

    Returns:
        CSS string like 'font-size: 14px; font-weight: 400;'
    """
    family = family or FONT_FAMILY_PRIMARY
    return f'font-family: "{family}"; font-size: {size}px; font-weight: {weight};'


def title_lg_css() -> str:
    """CSS for large title."""
    return font_css(SIZE_TITLE_LG, 700)


def title_md_css() -> str:
    """CSS for medium title."""
    return font_css(SIZE_TITLE_MD, 600)


def title_sm_css() -> str:
    """CSS for small title."""
    return font_css(SIZE_TITLE_SM, 600)


def body_css() -> str:
    """CSS for body text."""
    return font_css(SIZE_BODY, 400)


def body_sm_css() -> str:
    """CSS for small body text."""
    return font_css(SIZE_BODY_SM, 400)


def caption_css() -> str:
    """CSS for caption text."""
    return font_css(SIZE_CAPTION, 400)


def label_css() -> str:
    """CSS for label text."""
    return font_css(SIZE_LABEL, 500)
