"""Applications view with Kanban-style status tracking."""

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.models import Application
from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.ui.components import IconButton, ToastManager
from curator_agent.ui.dialogs.application_dialog import ApplicationDialog
from curator_agent.ui.styles.colors import (
    ACCENT_PRIMARY,
    ACCENT_SUCCESS,
    BG_PRIMARY,
    BG_SECONDARY,
    BG_TERTIARY,
    BORDER_DEFAULT,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    URGENCY_CRITICAL,
    URGENCY_NONE,
    URGENCY_TRACKED,
    URGENCY_UPCOMING,
    URGENCY_URGENT,
)
from curator_agent.ui.styles.spacing import RADIUS_MD, RADIUS_SM, SPACE_LG, SPACE_MD, SPACE_SM
from curator_agent.utils.date_parser import format_relative_date


def get_application_urgency(app: Application) -> str:
    """Determine urgency based on deadline."""
    if not app.deadline:
        return "NONE"

    now = datetime.now()
    days_until = (app.deadline - now).days

    if days_until < 0:
        return "PAST"
    elif days_until <= 7:
        return "CRITICAL"
    elif days_until <= 14:
        return "URGENT"
    elif days_until <= 30:
        return "UPCOMING"
    else:
        return "TRACKED"


def get_urgency_color(urgency: str) -> str:
    """Get color for urgency level."""
    return {
        "CRITICAL": URGENCY_CRITICAL,
        "URGENT": URGENCY_URGENT,
        "UPCOMING": URGENCY_UPCOMING,
        "TRACKED": URGENCY_TRACKED,
        "NONE": URGENCY_NONE,
        "PAST": TEXT_MUTED,
    }.get(urgency, URGENCY_NONE)


def get_status_color(status: str) -> str:
    """Get color for application status."""
    return {
        "researching": "#6366f1",   # Indigo
        "preparing": "#f59e0b",      # Amber
        "submitted": "#3b82f6",      # Blue
        "waiting": "#8b5cf6",        # Purple
        "accepted": ACCENT_SUCCESS,  # Green
        "rejected": URGENCY_CRITICAL,  # Red
        "waitlisted": "#f97316",     # Orange
    }.get(status, TEXT_MUTED)


class ApplicationCard(QFrame):
    """Card widget for a single application."""

    clicked = Signal(int)
    double_clicked = Signal(int)
    status_changed = Signal(int, str)

    def __init__(self, application: Application) -> None:
        super().__init__()

        self.app_id = application.id
        self.app_status = application.status
        self._urgency = get_application_urgency(application)
        self._setup_ui(application)

    def _setup_ui(self, app: Application) -> None:
        """Set up card UI."""
        urgency_color = get_urgency_color(self._urgency)

        self.setStyleSheet(f"""
            ApplicationCard {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_SUBTLE};
                border-left: 3px solid {urgency_color};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_MD}px;
                margin: {SPACE_SM}px;
            }}
            ApplicationCard:hover {{
                background-color: {BG_SECONDARY};
                border-color: {ACCENT_PRIMARY};
            }}
        """)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE_SM)
        layout.setContentsMargins(0, 0, 0, 0)

        # Title
        title = QLabel(app.opportunity_name or "Unknown")
        title.setStyleSheet(f"""
            font-weight: 600;
            font-size: 13px;
            color: {TEXT_PRIMARY};
        """)
        title.setWordWrap(True)
        layout.addWidget(title)

        # Organization
        if app.organization:
            org = QLabel(app.organization)
            org.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
            layout.addWidget(org)

        # Deadline with urgency indicator
        if app.deadline:
            deadline_text = format_relative_date(app.deadline)
            deadline = QLabel(f"⏰ {deadline_text}")
            deadline.setStyleSheet(f"color: {urgency_color}; font-size: 11px; font-weight: 500;")
            layout.addWidget(deadline)

        # Type if available
        if hasattr(app, 'opportunity_type') and app.opportunity_type:
            type_label = QLabel(app.opportunity_type.upper())
            type_label.setStyleSheet(f"""
                color: {TEXT_MUTED};
                font-size: 10px;
                font-weight: 500;
                letter-spacing: 0.5px;
            """)
            layout.addWidget(type_label)

    def mousePressEvent(self, event) -> None:
        """Handle click."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.app_id)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        """Handle double click for editing."""
        self.double_clicked.emit(self.app_id)
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:
        """Show context menu for status changes."""
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_SM}px 0;
            }}
            QMenu::item {{
                padding: {SPACE_SM}px {SPACE_LG}px;
                color: {TEXT_PRIMARY};
            }}
            QMenu::item:selected {{
                background-color: {BG_TERTIARY};
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {BORDER_SUBTLE};
                margin: {SPACE_SM}px 0;
            }}
        """)

        # Edit action
        edit_action = menu.addAction("✏️  Edit...")
        edit_action.triggered.connect(lambda: self.double_clicked.emit(self.app_id))

        menu.addSeparator()

        # Status change actions
        statuses = [
            ("researching", "📋  Move to Researching"),
            ("preparing", "📝  Move to Preparing"),
            ("submitted", "📤  Move to Submitted"),
            ("waiting", "⏳  Move to Waiting"),
            ("accepted", "✅  Mark as Accepted"),
            ("rejected", "❌  Mark as Rejected"),
            ("waitlisted", "📋  Mark as Waitlisted"),
        ]

        for status_value, label in statuses:
            if status_value != self.app_status:
                action = menu.addAction(label)
                action.triggered.connect(
                    lambda checked, s=status_value: self.status_changed.emit(self.app_id, s)
                )

        menu.exec(event.globalPos())


class StatusColumn(QFrame):
    """Column for a specific status in Kanban board."""

    def __init__(self, status: str, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self.status = status
        self._status_color = get_status_color(status)
        self._setup_ui(title)

    def _setup_ui(self, title: str) -> None:
        """Set up column UI."""
        self.setStyleSheet(f"""
            StatusColumn {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        self.setMinimumWidth(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        layout.setSpacing(SPACE_SM)

        # Header with status indicator
        header_layout = QHBoxLayout()
        header_layout.setSpacing(SPACE_SM)

        # Status dot
        status_dot = QLabel("●")
        status_dot.setStyleSheet(f"color: {self._status_color}; font-size: 12px;")
        header_layout.addWidget(status_dot)

        # Title
        header = QLabel(title)
        header.setStyleSheet(f"""
            font-size: 13px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
        """)
        header_layout.addWidget(header)

        header_layout.addStretch()

        # Count badge
        self.count_label = QLabel("0")
        self.count_label.setStyleSheet(f"""
            background-color: {BG_TERTIARY};
            color: {TEXT_MUTED};
            font-size: 11px;
            font-weight: 500;
            padding: 2px 8px;
            border-radius: 10px;
        """)
        header_layout.addWidget(self.count_label)

        layout.addLayout(header_layout)

        # Separator
        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet(f"background-color: {BORDER_SUBTLE};")
        layout.addWidget(separator)

        # Scroll area for cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background-color: {BG_SECONDARY};
                width: 8px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {BORDER_DEFAULT};
                border-radius: 4px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {TEXT_MUTED};
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {{
                height: 0;
            }}
        """)

        self.cards_widget = QWidget()
        self.cards_widget.setStyleSheet("background-color: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_widget)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.cards_layout.setSpacing(SPACE_SM)
        self.cards_layout.setContentsMargins(0, SPACE_SM, 0, SPACE_SM)

        scroll.setWidget(self.cards_widget)
        layout.addWidget(scroll)

    def add_card(self, card: ApplicationCard) -> None:
        """Add a card to this column."""
        self.cards_layout.addWidget(card)

    def clear_cards(self) -> None:
        """Remove all cards."""
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def update_count(self, count: int) -> None:
        """Update the count label."""
        self.count_label.setText(str(count))
        if count > 0:
            self.count_label.setStyleSheet(f"""
                background-color: {self._status_color}22;
                color: {self._status_color};
                font-size: 11px;
                font-weight: 600;
                padding: 2px 8px;
                border-radius: 10px;
            """)
        else:
            self.count_label.setStyleSheet(f"""
                background-color: {BG_TERTIARY};
                color: {TEXT_MUTED};
                font-size: 11px;
                font-weight: 500;
                padding: 2px 8px;
                border-radius: 10px;
            """)


class ApplicationsView(QWidget):
    """Kanban-style view for tracking applications."""

    application_selected = Signal(int)

    # Status workflow
    STATUSES: list[tuple[str, str]] = [
        ("researching", "Researching"),
        ("preparing", "Preparing"),
        ("submitted", "Submitted"),
        ("waiting", "Waiting"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
    ]

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._applications: list[Application] = []
        self._columns: dict[str, StatusColumn] = {}
        self._toast_manager = ToastManager(self)

        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        """Set up the UI layout."""
        self.setStyleSheet(f"background-color: {BG_PRIMARY};")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        main_layout.setSpacing(SPACE_LG)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(SPACE_MD)

        # Title and subtitle
        title_section = QVBoxLayout()
        title_section.setSpacing(2)

        title = QLabel("Applications")
        title.setStyleSheet(f"""
            font-size: 20px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
        """)
        title_section.addWidget(title)

        self.subtitle = QLabel("Track your opportunity applications")
        self.subtitle.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        title_section.addWidget(self.subtitle)

        header_layout.addLayout(title_section)
        header_layout.addStretch()

        # Toolbar buttons
        self.add_btn = IconButton(
            icon_char="+",
            tooltip="New Application",
            size=32,
        )
        self.add_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {ACCENT_PRIMARY};
                color: white;
                border: none;
                border-radius: {RADIUS_SM}px;
                font-size: 18px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: #3b82f6;
            }}
        """)
        self.add_btn.clicked.connect(self._on_add)
        header_layout.addWidget(self.add_btn)

        self.refresh_btn = IconButton(
            icon_char="⟳",
            tooltip="Refresh",
            size=32,
        )
        self.refresh_btn.clicked.connect(self.refresh)
        header_layout.addWidget(self.refresh_btn)

        main_layout.addLayout(header_layout)

        # Stats bar
        self.stats_bar = QFrame()
        self.stats_bar.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_MD}px;
                padding: {SPACE_MD}px;
            }}
        """)
        stats_layout = QHBoxLayout(self.stats_bar)
        stats_layout.setContentsMargins(SPACE_MD, SPACE_SM, SPACE_MD, SPACE_SM)
        stats_layout.setSpacing(SPACE_LG)

        self.total_label = self._create_stat_label("Total", "0")
        stats_layout.addWidget(self.total_label)

        self.active_label = self._create_stat_label("Active", "0")
        stats_layout.addWidget(self.active_label)

        self.submitted_label = self._create_stat_label("Submitted", "0")
        stats_layout.addWidget(self.submitted_label)

        self.success_label = self._create_stat_label("Accepted", "0")
        stats_layout.addWidget(self.success_label)

        stats_layout.addStretch()

        main_layout.addWidget(self.stats_bar)

        # Kanban board
        board_widget = QWidget()
        board_layout = QHBoxLayout(board_widget)
        board_layout.setContentsMargins(0, 0, 0, 0)
        board_layout.setSpacing(SPACE_MD)

        for status, title in self.STATUSES:
            column = StatusColumn(status, title)
            self._columns[status] = column
            board_layout.addWidget(column)

        main_layout.addWidget(board_widget, 1)

    def _create_stat_label(self, title: str, value: str) -> QWidget:
        """Create a stat display widget."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        value_label = QLabel(value)
        value_label.setObjectName("value")
        value_label.setStyleSheet(f"""
            font-size: 16px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
        """)
        layout.addWidget(value_label)

        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(title_label)

        return widget

    def _update_stat(self, widget: QWidget, value: int) -> None:
        """Update a stat widget's value."""
        value_label = widget.findChild(QLabel, "value")
        if value_label:
            value_label.setText(str(value))

    def refresh(self) -> None:
        """Refresh applications from database."""
        # Clear all columns
        for column in self._columns.values():
            column.clear_cards()

        # Load applications
        with session_scope() as session:
            repo = ApplicationRepository(session)
            self._applications = repo.get_all()

            # Group by status
            by_status: dict[str, list[Application]] = {}
            for app in self._applications:
                status = app.status
                if status not in by_status:
                    by_status[status] = []
                by_status[status].append(app)

            # Populate columns
            for status, column in self._columns.items():
                apps = by_status.get(status, [])
                column.update_count(len(apps))

                # Sort by deadline (urgent first)
                apps.sort(key=lambda a: a.deadline or datetime.max)

                for app in apps:
                    card = ApplicationCard(app)
                    card.clicked.connect(self._on_card_clicked)
                    card.double_clicked.connect(self._on_card_double_clicked)
                    card.status_changed.connect(self._on_card_status_changed)
                    column.add_card(card)

            # Update stats
            total = len(self._applications)
            active = sum(1 for a in self._applications if a.status in ['researching', 'preparing'])
            submitted = sum(1 for a in self._applications if a.status in ['submitted', 'waiting'])
            accepted = sum(1 for a in self._applications if a.status == 'accepted')

            self._update_stat(self.total_label, total)
            self._update_stat(self.active_label, active)
            self._update_stat(self.submitted_label, submitted)
            self._update_stat(self.success_label, accepted)

            self.subtitle.setText(f"Tracking {total} applications")

    def _on_add(self) -> None:
        """Handle add new application."""
        dialog = ApplicationDialog(self)
        dialog.application_saved.connect(self._on_application_saved)
        dialog.exec()

    def _on_card_clicked(self, app_id: int) -> None:
        """Handle card click."""
        self.application_selected.emit(app_id)

    def _on_card_double_clicked(self, app_id: int) -> None:
        """Handle card double click for editing."""
        dialog = ApplicationDialog(self, application_id=app_id)
        dialog.application_saved.connect(self._on_application_saved)
        dialog.exec()

    def _on_card_status_changed(self, app_id: int, new_status: str) -> None:
        """Handle status change from card context menu."""
        with session_scope() as session:
            repo = ApplicationRepository(session)
            app = repo.get_by_id(app_id)
            if app:
                old_status = app.status
                app.status = new_status
                # Auto-set submitted date when moving to submitted
                if new_status == "submitted" and not app.submitted_date:
                    app.submitted_date = datetime.now()
                repo.update(app)

                self._toast_manager.show_toast(
                    f"Moved to {new_status.title()}",
                    "success"
                )

        self.refresh()

    def _on_application_saved(self, app_id: int) -> None:
        """Handle application saved."""
        self._toast_manager.show_toast("Application saved", "success")
        self.refresh()
