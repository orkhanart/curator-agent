"""Spacing and layout constants for Curator Agent.

Design System Reference: tasks/prd-ui-redesign.md

Spacing Scale:
- xs:   4px  - Tight gaps
- sm:   8px  - Compact spacing
- md:   12px - Default spacing
- lg:   16px - Section spacing
- xl:   24px - Major sections
- 2xl:  32px - Page margins

Border Radius:
- sm:   4px  - Buttons, inputs
- md:   8px  - Cards, panels
- lg:   12px - Modals, popovers
- full: 9999px - Pills, badges

Shadows (for dark theme):
- sm:   0 1px 2px rgba(0,0,0,0.3)
- md:   0 4px 6px rgba(0,0,0,0.4)
- lg:   0 10px 15px rgba(0,0,0,0.5)
"""

# =============================================================================
# SPACING SCALE (in pixels)
# =============================================================================

SPACE_XS = 4
SPACE_SM = 8
SPACE_MD = 12
SPACE_LG = 16
SPACE_XL = 24
SPACE_2XL = 32


# =============================================================================
# BORDER RADIUS (in pixels)
# =============================================================================

RADIUS_SM = 4
RADIUS_MD = 8
RADIUS_LG = 12
RADIUS_FULL = 9999


# =============================================================================
# COMPONENT HEIGHTS (in pixels)
# =============================================================================

# Standard input/button height
HEIGHT_INPUT = 36
HEIGHT_INPUT_SM = 28
HEIGHT_INPUT_LG = 44

# Table row heights
HEIGHT_TABLE_ROW = 56
HEIGHT_TABLE_ROW_COMPACT = 40
HEIGHT_TABLE_HEADER = 44

# Toolbar height
HEIGHT_TOOLBAR = 48

# Tab bar height
HEIGHT_TAB_BAR = 40

# Status bar height
HEIGHT_STATUS_BAR = 28

# Badge height
HEIGHT_BADGE = 22
HEIGHT_BADGE_SM = 18


# =============================================================================
# COMPONENT WIDTHS (in pixels)
# =============================================================================

# Sidebar/filter panel
WIDTH_SIDEBAR = 240
WIDTH_SIDEBAR_MIN = 200
WIDTH_SIDEBAR_MAX = 320

# Detail panel
WIDTH_DETAIL = 320
WIDTH_DETAIL_MIN = 280
WIDTH_DETAIL_MAX = 400

# Icon sizes
ICON_SM = 16
ICON_MD = 20
ICON_LG = 24
ICON_XL = 32


# =============================================================================
# SHADOWS (CSS strings)
# =============================================================================

SHADOW_SM = "0 1px 2px rgba(0, 0, 0, 0.3)"
SHADOW_MD = "0 4px 6px rgba(0, 0, 0, 0.4)"
SHADOW_LG = "0 10px 15px rgba(0, 0, 0, 0.5)"


# =============================================================================
# ANIMATION DURATIONS (in milliseconds)
# =============================================================================

DURATION_FAST = 100
DURATION_NORMAL = 150
DURATION_SLOW = 300


# =============================================================================
# LAYOUT HELPERS
# =============================================================================

def margin(value: int) -> str:
    """Generate margin CSS for all sides."""
    return f"margin: {value}px;"


def margin_v(value: int) -> str:
    """Generate vertical margin CSS."""
    return f"margin-top: {value}px; margin-bottom: {value}px;"


def margin_h(value: int) -> str:
    """Generate horizontal margin CSS."""
    return f"margin-left: {value}px; margin-right: {value}px;"


def padding(value: int) -> str:
    """Generate padding CSS for all sides."""
    return f"padding: {value}px;"


def padding_v(value: int) -> str:
    """Generate vertical padding CSS."""
    return f"padding-top: {value}px; padding-bottom: {value}px;"


def padding_h(value: int) -> str:
    """Generate horizontal padding CSS."""
    return f"padding-left: {value}px; padding-right: {value}px;"


def border_radius(value: int) -> str:
    """Generate border-radius CSS."""
    return f"border-radius: {value}px;"


def gap(value: int) -> str:
    """Generate spacing value for layouts (returns int for use with setSpacing)."""
    return value
