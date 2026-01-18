"""Dashboard view showing urgent deadlines and summary statistics."""

from datetime import datetime, timedelta
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.core.repositories.contacts import ContactRepository
from curator_agent.core.repositories.events import EventRepository
from curator_agent.core.repositories.institutions import InstitutionRepository
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.partnerships import PartnershipRepository
from curator_agent.ui.styles.colors import (
    ACCENT_PRIMARY,
    ACCENT_SUCCESS,
    ACCENT_WARNING,
    ACCENT_ERROR,
    BG_PRIMARY,
    BG_SECONDARY,
    BG_TERTIARY,
    BORDER_DEFAULT,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)

# Alias for clarity
ACCENT_DANGER = ACCENT_ERROR
from curator_agent.ui.styles.spacing import (
    RADIUS_MD,
    RADIUS_SM,
    SPACE_LG,
    SPACE_MD,
    SPACE_SM,
    SPACE_XL,
)


class StatCard(QFrame):
    """A statistics card showing a number and label."""

    clicked = Signal()

    def __init__(
        self,
        title: str,
        value: str = "0",
        subtitle: str = "",
        color: str = ACCENT_PRIMARY,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._color = color
        self._setup_ui(title, value, subtitle)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _setup_ui(self, title: str, value: str, subtitle: str) -> None:
        self.setStyleSheet(f"""
            StatCard {{
                background-color: {BG_SECONDARY};
                border-top: 1px solid {BORDER_SUBTLE};
                border-right: 1px solid {BORDER_SUBTLE};
                border-bottom: 1px solid {BORDER_SUBTLE};
                border-left: 4px solid {self._color};
                border-radius: {RADIUS_MD}px;
            }}
            StatCard:hover {{
                background-color: {BG_TERTIARY};
                border-top: 1px solid {BORDER_DEFAULT};
                border-right: 1px solid {BORDER_DEFAULT};
                border-bottom: 1px solid {BORDER_DEFAULT};
                border-left: 4px solid {self._color};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        layout.setSpacing(SPACE_SM)

        # Title
        title_label = QLabel(title)
        title_label.setStyleSheet(f"""
            color: {TEXT_MUTED};
            font-size: 11px;
            font-weight: 500;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            background: transparent;
        """)
        layout.addWidget(title_label)

        # Value
        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-size: 32px;
            font-weight: 700;
            background: transparent;
        """)
        layout.addWidget(self.value_label)

        # Subtitle
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setStyleSheet(f"""
            color: {TEXT_SECONDARY};
            font-size: 12px;
            background: transparent;
        """)
        layout.addWidget(self.subtitle_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)

    def set_subtitle(self, subtitle: str) -> None:
        self.subtitle_label.setText(subtitle)

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()
        super().mousePressEvent(event)


class DeadlineItem(QFrame):
    """A single deadline item in the list."""

    clicked = Signal(str)  # Emits opportunity ID

    def __init__(
        self,
        opp_id: str,
        title: str,
        org: str,
        deadline: datetime,
        opp_type: str,
        urgency: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._opp_id = opp_id
        self._setup_ui(title, org, deadline, opp_type, urgency)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _setup_ui(self, title: str, org: str, deadline: datetime, opp_type: str, urgency: str) -> None:
        # Urgency colors
        urgency_colors = {
            "CRITICAL": ACCENT_DANGER,
            "URGENT": ACCENT_WARNING,
            "UPCOMING": ACCENT_PRIMARY,
        }
        border_color = urgency_colors.get(urgency, BORDER_SUBTLE)

        self.setStyleSheet(f"""
            DeadlineItem {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                border-left: 3px solid {border_color};
            }}
            DeadlineItem:hover {{
                background-color: {BG_TERTIARY};
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        layout.setSpacing(SPACE_MD)

        # Left: Info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        title_label = QLabel(title)
        title_label.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-size: 13px;
            font-weight: 500;
            background: transparent;
        """)
        title_label.setWordWrap(True)
        info_layout.addWidget(title_label)

        org_label = QLabel(org)
        org_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; background: transparent;")
        info_layout.addWidget(org_label)

        layout.addLayout(info_layout, 1)

        # Right: Deadline and type
        right_layout = QVBoxLayout()
        right_layout.setSpacing(2)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        # Days remaining
        days_left = (deadline - datetime.now()).days
        if days_left < 0:
            days_text = "PASSED"
            days_color = TEXT_MUTED
        elif days_left == 0:
            days_text = "TODAY"
            days_color = ACCENT_DANGER
        elif days_left == 1:
            days_text = "TOMORROW"
            days_color = ACCENT_DANGER
        elif days_left <= 7:
            days_text = f"{days_left} days"
            days_color = ACCENT_DANGER
        elif days_left <= 14:
            days_text = f"{days_left} days"
            days_color = ACCENT_WARNING
        else:
            days_text = f"{days_left} days"
            days_color = TEXT_SECONDARY

        days_label = QLabel(days_text)
        days_label.setStyleSheet(f"""
            color: {days_color};
            font-size: 12px;
            font-weight: 600;
            background: transparent;
        """)
        days_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_layout.addWidget(days_label)

        # Date
        date_label = QLabel(deadline.strftime("%b %d"))
        date_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; background: transparent;")
        date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_layout.addWidget(date_label)

        # Type badge
        type_label = QLabel(opp_type.title() if opp_type else "")
        type_label.setStyleSheet(f"""
            color: {TEXT_MUTED};
            font-size: 10px;
            background-color: {BG_TERTIARY};
            padding: 2px 6px;
            border-radius: 4px;
        """)
        type_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_layout.addWidget(type_label)

        layout.addLayout(right_layout)

    def mousePressEvent(self, event) -> None:
        self.clicked.emit(self._opp_id)
        super().mousePressEvent(event)


class DeadlineSection(QFrame):
    """Section showing deadlines for a specific urgency level."""

    opportunity_clicked = Signal(str)

    def __init__(
        self,
        title: str,
        color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._color = color
        self._title = title
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setStyleSheet(f"""
            DeadlineSection {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_MD}px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        layout.setSpacing(SPACE_SM)

        # Header with count
        header_layout = QHBoxLayout()
        self.header = QLabel(self._title)
        self.header.setStyleSheet(f"""
            color: {self._color};
            font-size: 11px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            background: transparent;
        """)
        header_layout.addWidget(self.header)

        self.count_label = QLabel("0")
        self.count_label.setStyleSheet(f"""
            color: {self._color};
            font-size: 11px;
            font-weight: 600;
            background-color: {BG_TERTIARY};
            padding: 2px 8px;
            border-radius: 10px;
        """)
        header_layout.addWidget(self.count_label)
        header_layout.addStretch()
        layout.addLayout(header_layout)

        # Scrollable items container
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"""
            QScrollArea {{
                background-color: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background-color: {BG_TERTIARY};
                width: 6px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {BORDER_DEFAULT};
                border-radius: 3px;
                min-height: 20px;
            }}
        """)

        self.items_widget = QWidget()
        self.items_widget.setStyleSheet("background-color: transparent;")
        self.items_layout = QVBoxLayout(self.items_widget)
        self.items_layout.setContentsMargins(0, 0, 0, 0)
        self.items_layout.setSpacing(SPACE_SM)
        self.items_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        scroll.setWidget(self.items_widget)
        layout.addWidget(scroll, 1)

        # Empty state
        self.empty_label = QLabel("No deadlines in this period")
        self.empty_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; background: transparent;")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.hide()
        layout.addWidget(self.empty_label)

    def set_items(self, opportunities: list) -> None:
        # Clear existing
        while self.items_layout.count():
            item = self.items_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Update count
        self.count_label.setText(str(len(opportunities)))

        if not opportunities:
            self.empty_label.show()
            self.items_widget.hide()
            return

        self.empty_label.hide()
        self.items_widget.show()

        for opp in opportunities:
            urgency = self._get_urgency(opp.deadline)
            item = DeadlineItem(
                opp_id=opp.id,
                title=opp.title,
                org=opp.org_name or "",
                deadline=opp.deadline,
                opp_type=opp.type or "",
                urgency=urgency,
            )
            item.clicked.connect(self.opportunity_clicked.emit)
            self.items_layout.addWidget(item)

        # Add stretch at the end to push items to top
        self.items_layout.addStretch()

    def _get_urgency(self, deadline: datetime) -> str:
        if not deadline:
            return "TRACKED"
        days = (deadline - datetime.now()).days
        if days <= 7:
            return "CRITICAL"
        elif days <= 14:
            return "URGENT"
        else:
            return "UPCOMING"


class DashboardView(QWidget):
    """Main dashboard view with statistics and urgent deadlines."""

    navigate_to_opportunities = Signal()
    navigate_to_applications = Signal()
    navigate_to_events = Signal()
    navigate_to_contacts = Signal()
    opportunity_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        self.setStyleSheet(f"background-color: {BG_PRIMARY};")

        # Main scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { border: none; }")

        content = QWidget()
        main_layout = QVBoxLayout(content)
        main_layout.setContentsMargins(SPACE_XL, SPACE_XL, SPACE_XL, SPACE_XL)
        main_layout.setSpacing(SPACE_XL)

        # Header
        header_layout = QVBoxLayout()
        header_layout.setSpacing(SPACE_SM)

        title = QLabel("Dashboard")
        title.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-size: 24px;
            font-weight: 700;
            background: transparent;
        """)
        header_layout.addWidget(title)

        self.subtitle = QLabel("Overview of your opportunities and deadlines")
        self.subtitle.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; background: transparent;")
        header_layout.addWidget(self.subtitle)

        main_layout.addLayout(header_layout)

        # Statistics cards
        stats_layout = QGridLayout()
        stats_layout.setSpacing(SPACE_MD)

        self.opp_card = StatCard("Opportunities", "0", "Total tracked", ACCENT_PRIMARY)
        self.opp_card.clicked.connect(self.navigate_to_opportunities.emit)
        stats_layout.addWidget(self.opp_card, 0, 0)

        self.critical_card = StatCard("Critical", "0", "Due in 7 days", ACCENT_DANGER)
        self.critical_card.clicked.connect(self.navigate_to_opportunities.emit)
        stats_layout.addWidget(self.critical_card, 0, 1)

        self.apps_card = StatCard("Applications", "0", "In progress", ACCENT_WARNING)
        self.apps_card.clicked.connect(self.navigate_to_applications.emit)
        stats_layout.addWidget(self.apps_card, 0, 2)

        self.events_card = StatCard("Events", "0", "Upcoming", ACCENT_SUCCESS)
        self.events_card.clicked.connect(self.navigate_to_events.emit)
        stats_layout.addWidget(self.events_card, 0, 3)

        main_layout.addLayout(stats_layout)

        # Urgent Deadlines Section
        deadlines_header = QLabel("Upcoming Deadlines")
        deadlines_header.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-size: 18px;
            font-weight: 600;
            background: transparent;
        """)
        main_layout.addWidget(deadlines_header)

        # Deadline sections in a container with fixed height
        deadlines_container = QWidget()
        deadlines_container.setMinimumHeight(350)
        deadlines_container.setMaximumHeight(450)
        deadlines_layout = QHBoxLayout(deadlines_container)
        deadlines_layout.setContentsMargins(0, 0, 0, 0)
        deadlines_layout.setSpacing(SPACE_MD)

        # Critical (7 days)
        self.critical_section = DeadlineSection("Critical (7 days)", ACCENT_DANGER)
        self.critical_section.opportunity_clicked.connect(self.opportunity_selected.emit)
        self.critical_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        deadlines_layout.addWidget(self.critical_section, 1)

        # Urgent (8-14 days)
        self.urgent_section = DeadlineSection("Urgent (8-14 days)", ACCENT_WARNING)
        self.urgent_section.opportunity_clicked.connect(self.opportunity_selected.emit)
        self.urgent_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        deadlines_layout.addWidget(self.urgent_section, 1)

        # Upcoming (15-30 days)
        self.upcoming_section = DeadlineSection("Upcoming (15-30 days)", ACCENT_PRIMARY)
        self.upcoming_section.opportunity_clicked.connect(self.opportunity_selected.emit)
        self.upcoming_section.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        deadlines_layout.addWidget(self.upcoming_section, 1)

        main_layout.addWidget(deadlines_container)

        # Application Status Section
        apps_header = QLabel("Application Status")
        apps_header.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-size: 18px;
            font-weight: 600;
            margin-top: {SPACE_MD}px;
            background: transparent;
        """)
        main_layout.addWidget(apps_header)

        # Application status cards
        apps_layout = QGridLayout()
        apps_layout.setSpacing(SPACE_MD)

        self.preparing_card = StatCard("Preparing", "0", "Getting ready", ACCENT_WARNING)
        apps_layout.addWidget(self.preparing_card, 0, 0)

        self.submitted_card = StatCard("Submitted", "0", "Awaiting response", ACCENT_PRIMARY)
        apps_layout.addWidget(self.submitted_card, 0, 1)

        self.accepted_card = StatCard("Accepted", "0", "Congratulations!", ACCENT_SUCCESS)
        apps_layout.addWidget(self.accepted_card, 0, 2)

        self.rejected_card = StatCard("Rejected", "0", "Keep trying", TEXT_MUTED)
        apps_layout.addWidget(self.rejected_card, 0, 3)

        main_layout.addLayout(apps_layout)

        # Stretch to push content to top
        main_layout.addStretch()

        scroll.setWidget(content)

        # Set scroll as main layout
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(scroll)

    def refresh(self) -> None:
        """Refresh all dashboard data."""
        with session_scope() as session:
            # Opportunities stats
            opp_repo = OpportunityRepository(session)
            total_opps = opp_repo.count()
            self.opp_card.set_value(str(total_opps))

            # Critical deadlines (7 days)
            critical = opp_repo.get_critical_deadlines(days=7)
            self.critical_card.set_value(str(len(critical)))
            self.critical_section.set_items(critical)

            # Urgent deadlines (8-14 days)
            now = datetime.now()
            urgent = opp_repo.get_by_deadline_range(
                now + timedelta(days=8),
                now + timedelta(days=14),
                exclude_statuses=["dismissed", "applied"]
            )
            self.urgent_section.set_items(urgent)

            # Upcoming deadlines (15-30 days)
            upcoming = opp_repo.get_by_deadline_range(
                now + timedelta(days=15),
                now + timedelta(days=30),
                exclude_statuses=["dismissed", "applied"]
            )
            self.upcoming_section.set_items(upcoming)

            # Applications stats
            app_repo = ApplicationRepository(session)
            active_apps = len(app_repo.get_active())
            self.apps_card.set_value(str(active_apps))

            # Application status breakdown
            stats = app_repo.get_stats()
            self.preparing_card.set_value(str(stats.get("preparing", 0) + stats.get("researching", 0)))
            self.submitted_card.set_value(str(stats.get("submitted", 0) + stats.get("waiting", 0)))
            self.accepted_card.set_value(str(stats.get("accepted", 0)))
            self.rejected_card.set_value(str(stats.get("rejected", 0)))

            # Events count
            event_repo = EventRepository(session)
            events = event_repo.get_upcoming(days=90)
            self.events_card.set_value(str(len(events)))

            # Update subtitle with last refresh time
            self.subtitle.setText(f"Last updated: {datetime.now().strftime('%H:%M')}")
