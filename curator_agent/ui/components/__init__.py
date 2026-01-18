"""Reusable UI components for Curator Agent.

Design System Reference: tasks/prd-ui-redesign.md

This package provides modern, styled components that follow the
design system specifications for the Curator Agent application.

Components:
- Badge: UrgencyBadge, UrgencyDot, TypeBadge, CountBadge
- PillButton: PillToggleButton, PillButtonGroup, FilterPillGroup
- RelevanceBar: RelevanceBar, RelevanceIndicator
- IconButton: IconButton, ActionButton
- Toast: Toast, ToastManager, ToastType
- LogTerminal: LogTerminalWidget, QtLogHandler
"""

from curator_agent.ui.components.badge import (
    CountBadge,
    TypeBadge,
    UrgencyBadge,
    UrgencyDot,
)

from curator_agent.ui.components.pill_button import (
    FilterPillGroup,
    PillButtonGroup,
    PillToggleButton,
)

from curator_agent.ui.components.relevance_bar import (
    RelevanceBar,
    RelevanceIndicator,
)

from curator_agent.ui.components.icon_button import (
    ActionButton,
    IconButton,
)

from curator_agent.ui.components.toast import (
    Toast,
    ToastManager,
    ToastType,
)

from curator_agent.ui.components.log_terminal import (
    LogTerminalWidget,
    QtLogHandler,
)

__all__ = [
    # Badge components
    "CountBadge",
    "TypeBadge",
    "UrgencyBadge",
    "UrgencyDot",
    # Pill button components
    "FilterPillGroup",
    "PillButtonGroup",
    "PillToggleButton",
    # Progress components
    "RelevanceBar",
    "RelevanceIndicator",
    # Button components
    "ActionButton",
    "IconButton",
    # Toast components
    "Toast",
    "ToastManager",
    "ToastType",
    # Log components
    "LogTerminalWidget",
    "QtLogHandler",
]
