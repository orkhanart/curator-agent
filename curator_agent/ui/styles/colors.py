"""Color system for Curator Agent dark theme.

Design System Reference: tasks/prd-ui-redesign.md
"""

from typing import Tuple

from PySide6.QtGui import QColor


# =============================================================================
# BACKGROUNDS
# =============================================================================
# Main app background - darkest
BG_PRIMARY = "#0d0d0d"
# Cards, panels - slightly lighter
BG_SECONDARY = "#1a1a1a"
# Elevated elements - even lighter
BG_TERTIARY = "#262626"
# Hover states
BG_HOVER = "#2d2d2d"
# Selected row (blue tint)
BG_SELECTED = "#1e3a5f"

# =============================================================================
# TEXT
# =============================================================================
# Main text - white
TEXT_PRIMARY = "#ffffff"
# Descriptions, metadata - muted
TEXT_SECONDARY = "#a1a1a1"
# Placeholders, disabled - very muted
TEXT_TERTIARY = "#6b6b6b"
# Text on light backgrounds
TEXT_INVERSE = "#0d0d0d"

# =============================================================================
# ACCENT (Interactive elements)
# =============================================================================
# Primary interactive elements - blue
ACCENT_PRIMARY = "#3b82f6"
# Hover state
ACCENT_HOVER = "#2563eb"
# Pressed state
ACCENT_PRESSED = "#1d4ed8"

# =============================================================================
# SEMANTIC (Status colors)
# =============================================================================
# Critical deadlines (red)
CRITICAL = "#ef4444"
CRITICAL_BG = "#451a1a"
# Urgent deadlines (orange)
URGENT = "#f97316"
URGENT_BG = "#451f0d"
# Upcoming deadlines (yellow)
UPCOMING = "#eab308"
UPCOMING_BG = "#3d3508"
# Tracked/safe (green)
TRACKED = "#22c55e"
TRACKED_BG = "#0d3d1f"
# General states
SUCCESS = "#22c55e"
SUCCESS_BG = "#0d3d1f"
WARNING = "#f59e0b"
WARNING_BG = "#3d2f08"
ERROR = "#ef4444"
ERROR_BG = "#451a1a"
INFO = "#3b82f6"
INFO_BG = "#1e3a5f"

# =============================================================================
# BORDERS
# =============================================================================
# Default borders
BORDER_DEFAULT = "#2d2d2d"
# Subtle border for cards/panels
BORDER_SUBTLE = "#1f1f1f"
# Hover state borders
BORDER_HOVER = "#404040"
# Focus ring
BORDER_FOCUS = "#3b82f6"

# =============================================================================
# MUTED TEXT (alias for consistency)
# =============================================================================
TEXT_MUTED = TEXT_TERTIARY

# =============================================================================
# ACCENT COLORS (semantic aliases)
# =============================================================================
ACCENT_SUCCESS = SUCCESS
ACCENT_WARNING = WARNING
ACCENT_ERROR = ERROR

# =============================================================================
# URGENCY COLORS (semantic aliases)
# =============================================================================
URGENCY_CRITICAL = CRITICAL
URGENCY_URGENT = URGENT
URGENCY_UPCOMING = UPCOMING
URGENCY_TRACKED = TRACKED
URGENCY_NONE = TEXT_TERTIARY

# =============================================================================
# URGENCY MAPPING
# =============================================================================
URGENCY_COLORS = {
    "CRITICAL": CRITICAL,
    "URGENT": URGENT,
    "UPCOMING": UPCOMING,
    "TRACKED": TRACKED,
    "PASSED": TEXT_TERTIARY,
    "NONE": TEXT_TERTIARY,
}

URGENCY_BG_COLORS = {
    "CRITICAL": CRITICAL_BG,
    "URGENT": URGENT_BG,
    "UPCOMING": UPCOMING_BG,
    "TRACKED": TRACKED_BG,
    "PASSED": BG_TERTIARY,
    "NONE": BG_TERTIARY,
}

# =============================================================================
# TYPE COLORS (for opportunity type badges)
# =============================================================================
TYPE_COLORS = {
    "residency": "#8b5cf6",  # Purple
    "grant": "#22c55e",      # Green
    "festival": "#f97316",   # Orange
    "exhibition": "#3b82f6", # Blue
    "award": "#eab308",      # Yellow
    "conference": "#ec4899", # Pink
    "biennale": "#06b6d4",   # Cyan
    "art_fair": "#f43f5e",   # Rose
}

TYPE_BG_COLORS = {
    "residency": "#2d1f4d",
    "grant": "#0d3d1f",
    "festival": "#451f0d",
    "exhibition": "#1e3a5f",
    "award": "#3d3508",
    "conference": "#4d1f3d",
    "biennale": "#0d3d4d",
    "art_fair": "#4d1f2d",
}


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert hex color to RGB tuple."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """Convert RGB values to hex string."""
    return f"#{r:02x}{g:02x}{b:02x}"


def lighten(hex_color: str, factor: float = 0.1) -> str:
    """Lighten a color by a factor (0-1)."""
    r, g, b = hex_to_rgb(hex_color)
    r = min(255, int(r + (255 - r) * factor))
    g = min(255, int(g + (255 - g) * factor))
    b = min(255, int(b + (255 - b) * factor))
    return rgb_to_hex(r, g, b)


def darken(hex_color: str, factor: float = 0.1) -> str:
    """Darken a color by a factor (0-1)."""
    r, g, b = hex_to_rgb(hex_color)
    r = max(0, int(r * (1 - factor)))
    g = max(0, int(g * (1 - factor)))
    b = max(0, int(b * (1 - factor)))
    return rgb_to_hex(r, g, b)


def with_alpha(hex_color: str, alpha: float) -> str:
    """Return rgba() string with alpha (0-1)."""
    r, g, b = hex_to_rgb(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha})"


def to_qcolor(hex_color: str) -> QColor:
    """Convert hex color to QColor."""
    return QColor(hex_color)


def get_urgency_color(urgency: str) -> str:
    """Get color for deadline urgency level."""
    return URGENCY_COLORS.get(urgency, TEXT_TERTIARY)


def get_urgency_bg_color(urgency: str) -> str:
    """Get background color for deadline urgency level."""
    return URGENCY_BG_COLORS.get(urgency, BG_TERTIARY)


def get_type_color(opp_type: str) -> str:
    """Get color for opportunity type."""
    return TYPE_COLORS.get(opp_type.lower(), ACCENT_PRIMARY)


def get_type_bg_color(opp_type: str) -> str:
    """Get background color for opportunity type."""
    return TYPE_BG_COLORS.get(opp_type.lower(), BG_TERTIARY)
