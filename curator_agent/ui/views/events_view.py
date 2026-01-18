"""View for managing events (festivals, biennales, conferences).

Design System Reference: tasks/prd-ui-redesign.md

Redesigned with:
- Pill toggle buttons for filters
- Modern styled detail panel with urgency badges
- Toast notifications for actions
- Consistent spacing and colors
"""

import webbrowser
from datetime import datetime, timedelta
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.models import Event
from curator_agent.core.repositories.events import EventRepository
from curator_agent.ui.components import (
    IconButton,
    PillButtonGroup,
    RelevanceBar,
    ToastManager,
    TypeBadge,
    UrgencyBadge,
)
from curator_agent.ui.styles.colors import (
    BG_PRIMARY,
    BG_SECONDARY,
    BG_TERTIARY,
    BG_HOVER,
    BG_SELECTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_TERTIARY,
    BORDER_DEFAULT,
    ACCENT_PRIMARY,
    get_urgency_color,
)
from curator_agent.ui.styles.spacing import (
    HEIGHT_TABLE_ROW,
    RADIUS_MD,
    SPACE_SM,
    SPACE_MD,
    SPACE_LG,
)
from curator_agent.ui.styles.typography import title_md, body, caption


def get_event_urgency(event: Event) -> str:
    """Get urgency level based on event start date."""
    if not event.start_date:
        return "TRACKED"

    now = datetime.now()
    days_until = (event.start_date - now).days

    if days_until < 0:
        return "PAST"
    elif days_until <= 7:
        return "CRITICAL"
    elif days_until <= 30:
        return "URGENT"
    elif days_until <= 90:
        return "UPCOMING"
    else:
        return "TRACKED"


class EventFilterPanel(QFrame):
    """Filter panel for events."""

    filters_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("filterPanel")
        self._setup_ui()
        self._apply_style()

    def _apply_style(self) -> None:
        """Apply panel styling."""
        self.setStyleSheet(f"""
            QFrame#filterPanel {{
                background-color: {BG_SECONDARY};
                border-right: 1px solid {BORDER_DEFAULT};
            }}
            QGroupBox {{
                background-color: transparent;
                border: none;
                margin-top: 20px;
                padding-top: 12px;
                font-weight: 500;
                font-size: 11px;
                color: {TEXT_TERTIARY};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 0px;
                top: 4px;
            }}
            QCheckBox {{
                color: {TEXT_PRIMARY};
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border-radius: 4px;
                border: 1px solid {BORDER_DEFAULT};
                background-color: {BG_TERTIARY};
            }}
            QCheckBox::indicator:checked {{
                background-color: {ACCENT_PRIMARY};
                border-color: {ACCENT_PRIMARY};
            }}
        """)

    def _setup_ui(self) -> None:
        """Set up the filter panel UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        layout.setSpacing(SPACE_LG)

        # Search
        search_group = QGroupBox("SEARCH")
        search_layout = QVBoxLayout(search_group)
        search_layout.setContentsMargins(0, 0, 0, 0)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search events...")
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: 6px;
                padding: 10px 12px;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {ACCENT_PRIMARY};
            }}
            QLineEdit::placeholder {{
                color: {TEXT_TERTIARY};
            }}
        """)
        self.search_input.textChanged.connect(self._on_filter_change)
        search_layout.addWidget(self.search_input)
        layout.addWidget(search_group)

        # Type filters
        type_group = QGroupBox("TYPE")
        type_layout = QVBoxLayout(type_group)
        type_layout.setContentsMargins(0, 0, 0, 0)

        self.type_pills = PillButtonGroup(
            options=[
                ("all", "All"),
                ("festival", "Festival"),
                ("biennale", "Biennale"),
                ("fair", "Art Fair"),
                ("conference", "Conference"),
                ("exhibition", "Exhibition"),
            ],
            exclusive=False,
        )
        for btn in self.type_pills._buttons.values():
            btn.setChecked(True)
        self.type_pills.selection_changed.connect(self._on_filter_change)
        type_layout.addWidget(self.type_pills)
        layout.addWidget(type_group)

        # Time filters
        time_group = QGroupBox("WHEN")
        time_layout = QVBoxLayout(time_group)
        time_layout.setContentsMargins(0, 0, 0, 0)

        self.time_pills = PillButtonGroup(
            options=[
                ("all", "All"),
                ("30", "30 Days"),
                ("90", "This Quarter"),
                ("365", "This Year"),
                ("past", "Past"),
            ],
            exclusive=True,
        )
        self.time_pills.selection_changed.connect(self._on_filter_change)
        time_layout.addWidget(self.time_pills)
        layout.addWidget(time_group)

        # Open call filter
        options_group = QGroupBox("OPTIONS")
        options_layout = QVBoxLayout(options_group)
        options_layout.setContentsMargins(0, 0, 0, 0)

        self.open_call_check = QCheckBox("Has Open Call")
        self.open_call_check.stateChanged.connect(self._on_filter_change)
        options_layout.addWidget(self.open_call_check)
        layout.addWidget(options_group)

        # Results count
        layout.addStretch()

        self.results_label = QLabel("Showing 0 events")
        self.results_label.setStyleSheet(f"""
            color: {TEXT_TERTIARY};
            font-size: 12px;
            padding: 8px 0;
            border-top: 1px solid {BORDER_DEFAULT};
        """)
        layout.addWidget(self.results_label)

    def _on_filter_change(self) -> None:
        """Handle any filter change."""
        self.filters_changed.emit()

    def get_filters(self) -> dict:
        """Get current filter values."""
        selected_types = self.type_pills.get_selected()
        if not selected_types or "all" in (selected_types if isinstance(selected_types, list) else [selected_types]):
            selected_types = None

        time_filter = self.time_pills.get_selected()

        return {
            "search": self.search_input.text().lower(),
            "types": selected_types if isinstance(selected_types, list) else ([selected_types] if selected_types else None),
            "time": None if time_filter == "all" else time_filter,
            "open_call_only": self.open_call_check.isChecked(),
        }

    def set_results_count(self, showing: int, total: int, open_calls: int) -> None:
        """Update results count label."""
        if showing == total:
            self.results_label.setText(f"{total} events ({open_calls} with open calls)")
        else:
            self.results_label.setText(f"{showing} of {total} events ({open_calls} with open calls)")


class EventDetailPanel(QFrame):
    """Detail panel for events."""

    open_website_requested = Signal()
    view_open_call_requested = Signal()
    track_clicked = Signal()
    archive_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("detailPanel")
        self._setup_ui()
        self._apply_style()
        self._clear()

    def _apply_style(self) -> None:
        """Apply panel styling."""
        self.setStyleSheet(f"""
            QFrame#detailPanel {{
                background-color: {BG_SECONDARY};
                border-left: 1px solid {BORDER_DEFAULT};
            }}
        """)

    def _setup_ui(self) -> None:
        """Set up the detail panel UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        layout.setSpacing(SPACE_MD)

        # Type badge
        self.type_badge = TypeBadge("")
        layout.addWidget(self.type_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        # Title
        self.title_label = QLabel("Select an event")
        self.title_label.setFont(title_md())
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(self.title_label)

        # Edition subtitle
        self.edition_label = QLabel("")
        self.edition_label.setFont(body())
        self.edition_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(self.edition_label)

        # Metadata card
        self.metadata_card = QFrame()
        self.metadata_card.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
                padding: 12px;
            }}
        """)
        metadata_layout = QVBoxLayout(self.metadata_card)
        metadata_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        metadata_layout.setSpacing(SPACE_SM)

        # Dates row
        dates_row = QHBoxLayout()
        dates_icon = QLabel("📅")
        dates_icon.setStyleSheet("background: transparent;")
        dates_row.addWidget(dates_icon)
        self.dates_label = QLabel("")
        self.dates_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        dates_row.addWidget(self.dates_label, 1)
        metadata_layout.addLayout(dates_row)

        # Location row
        location_row = QHBoxLayout()
        location_icon = QLabel("📍")
        location_icon.setStyleSheet("background: transparent;")
        location_row.addWidget(location_icon)
        self.location_label = QLabel("")
        self.location_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        location_row.addWidget(self.location_label, 1)
        metadata_layout.addLayout(location_row)

        # Website row
        website_row = QHBoxLayout()
        website_icon = QLabel("🔗")
        website_icon.setStyleSheet("background: transparent;")
        website_row.addWidget(website_icon)
        self.website_label = QLabel("")
        self.website_label.setStyleSheet(f"color: {ACCENT_PRIMARY}; background: transparent;")
        self.website_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.website_label.mousePressEvent = lambda e: self.open_website_requested.emit()
        website_row.addWidget(self.website_label, 1)
        metadata_layout.addLayout(website_row)

        # Theme row
        self.theme_row_widget = QWidget()
        theme_row = QHBoxLayout(self.theme_row_widget)
        theme_row.setContentsMargins(0, 0, 0, 0)
        theme_icon = QLabel("🎨")
        theme_icon.setStyleSheet("background: transparent;")
        theme_row.addWidget(theme_icon)
        self.theme_label = QLabel("")
        self.theme_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        self.theme_label.setWordWrap(True)
        theme_row.addWidget(self.theme_label, 1)
        metadata_layout.addWidget(self.theme_row_widget)

        layout.addWidget(self.metadata_card)

        # Open call section
        self.open_call_frame = QFrame()
        self.open_call_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
                border-left: 3px solid {ACCENT_PRIMARY};
            }}
        """)
        open_call_layout = QVBoxLayout(self.open_call_frame)
        open_call_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        open_call_layout.setSpacing(SPACE_SM)

        open_call_header = QLabel("Open Call")
        open_call_header.setFont(caption())
        open_call_header.setStyleSheet(f"color: {TEXT_TERTIARY}; background: transparent;")
        open_call_layout.addWidget(open_call_header)

        self.deadline_badge = UrgencyBadge("NONE")
        open_call_layout.addWidget(self.deadline_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        self.deadline_label = QLabel("")
        self.deadline_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent; font-weight: bold;")
        open_call_layout.addWidget(self.deadline_label)

        self.view_call_btn = IconButton("View Open Call →", variant="primary")
        self.view_call_btn.clicked.connect(self.view_open_call_requested.emit)
        open_call_layout.addWidget(self.view_call_btn)

        layout.addWidget(self.open_call_frame)

        # Description
        self.description_edit = QTextEdit()
        self.description_edit.setReadOnly(True)
        self.description_edit.setMaximumHeight(100)
        self.description_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: {BG_TERTIARY};
                border: none;
                border-radius: {RADIUS_MD}px;
                padding: 12px;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
        """)
        layout.addWidget(self.description_edit)

        # Action buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(SPACE_SM)

        self.open_btn = IconButton("Open URL ↗", variant="secondary")
        self.open_btn.clicked.connect(self.open_website_requested.emit)
        button_layout.addWidget(self.open_btn)

        self.track_btn = IconButton("★ Track", variant="primary")
        self.track_btn.clicked.connect(self.track_clicked.emit)
        button_layout.addWidget(self.track_btn)

        self.archive_btn = IconButton("📦 Archive", variant="ghost")
        self.archive_btn.clicked.connect(self.archive_clicked.emit)
        button_layout.addWidget(self.archive_btn)

        layout.addLayout(button_layout)

        # Stretch
        layout.addStretch()

    def _clear(self) -> None:
        """Clear all fields to default state."""
        self.type_badge.hide()
        self.title_label.setText("Select an event")
        self.edition_label.setText("")
        self.dates_label.setText("—")
        self.location_label.setText("—")
        self.website_label.setText("—")
        self.theme_label.setText("")
        self.theme_row_widget.hide()
        self.open_call_frame.hide()
        self.description_edit.setText("")

    def show_event(self, event: Event) -> None:
        """Display event details."""
        # Type badge
        if event.type:
            self.type_badge.set_type(event.type)
            self.type_badge.show()
        else:
            self.type_badge.hide()

        # Title
        self.title_label.setText(event.name)

        # Edition
        if event.edition:
            self.edition_label.setText(event.edition)
            self.edition_label.show()
        else:
            self.edition_label.hide()

        # Dates
        if event.start_date:
            if event.end_date:
                dates = f"{event.start_date.strftime('%b %d')} - {event.end_date.strftime('%b %d, %Y')}"
            else:
                dates = event.start_date.strftime("%B %d, %Y")
        else:
            dates = "TBD"
        self.dates_label.setText(dates)

        # Location
        location_parts = []
        if event.venue:
            location_parts.append(event.venue)
        if event.city:
            location_parts.append(event.city)
        if event.country:
            location_parts.append(event.country)
        self.location_label.setText(", ".join(location_parts) if location_parts else "—")

        # Website
        if event.website:
            display_url = event.website.replace("https://", "").replace("http://", "")[:40]
            self.website_label.setText(f"{display_url}...")
        else:
            self.website_label.setText("—")

        # Theme
        if event.theme:
            self.theme_label.setText(event.theme)
            self.theme_row_widget.show()
        else:
            self.theme_row_widget.hide()

        # Open call
        if event.has_open_call:
            self.open_call_frame.show()
            if event.open_call_deadline:
                urgency = get_event_urgency(event)
                self.deadline_badge.set_urgency(urgency)
                self.deadline_badge.show()
                self.deadline_label.setText(event.open_call_deadline.strftime("%B %d, %Y"))
            else:
                self.deadline_badge.hide()
                self.deadline_label.setText("Open (no deadline)")
        else:
            self.open_call_frame.hide()

        # Description
        self.description_edit.setText(event.description or "No description available.")


class EventsView(QWidget):
    """View for browsing and managing events."""

    event_selected = Signal(int)
    view_open_call_requested = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._events: list[Event] = []
        self._filtered: list[Event] = []
        self._selected_id: Optional[int] = None

        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        """Set up the UI layout."""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Main splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        # Left panel: Filters
        self.filter_panel = EventFilterPanel()
        self.filter_panel.filters_changed.connect(self._apply_filters)
        self.filter_panel.setMinimumWidth(200)
        self.filter_panel.setMaximumWidth(320)
        splitter.addWidget(self.filter_panel)

        # Center panel: Table
        self.table = self._create_table()
        splitter.addWidget(self.table)

        # Right panel: Details
        self.detail_panel = EventDetailPanel()
        self.detail_panel.open_website_requested.connect(self._open_website)
        self.detail_panel.view_open_call_requested.connect(self._view_open_call)
        self.detail_panel.track_clicked.connect(self._track_event)
        self.detail_panel.archive_clicked.connect(self._archive_event)
        self.detail_panel.setMinimumWidth(280)
        self.detail_panel.setMaximumWidth(400)
        splitter.addWidget(self.detail_panel)

        # Set splitter sizes
        splitter.setSizes([240, 600, 320])

    def _create_table(self) -> QTableWidget:
        """Create the events table."""
        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels([
            "", "Name", "Type", "Dates", "Location", "Open Call"
        ])

        # Configure header
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # Urgency indicator
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # Type
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Dates
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Location
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)  # Open Call

        table.setColumnWidth(0, 24)

        # Appearance
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)

        # Selection behavior
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        # Custom styling
        table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {BG_PRIMARY};
                alternate-background-color: #141414;
                gridline-color: transparent;
                border: none;
                selection-background-color: {BG_SELECTED};
            }}
            QTableWidget::item {{
                padding: 8px 12px;
                border: none;
                color: {TEXT_PRIMARY};
            }}
            QTableWidget::item:selected {{
                background-color: {BG_SELECTED};
                border-left: 3px solid {ACCENT_PRIMARY};
            }}
            QTableWidget::item:hover {{
                background-color: {BG_HOVER};
            }}
            QHeaderView::section {{
                background-color: {BG_SECONDARY};
                color: {TEXT_SECONDARY};
                padding: 12px;
                border: none;
                border-bottom: 1px solid {BORDER_DEFAULT};
                font-weight: 500;
                font-size: 12px;
            }}
        """)

        # Set row height
        table.verticalHeader().setDefaultSectionSize(HEIGHT_TABLE_ROW)

        # Connect selection
        table.itemSelectionChanged.connect(self._on_selection_changed)

        return table

    def refresh(self) -> None:
        """Refresh data from database."""
        with session_scope() as session:
            repo = EventRepository(session)
            self._events = repo.get_all()

        self._apply_filters()

    def _apply_filters(self) -> None:
        """Apply filters and update table."""
        filters = self.filter_panel.get_filters()
        now = datetime.now()

        filtered = []
        open_call_count = 0

        for event in self._events:
            # Search filter
            if filters["search"]:
                searchable = f"{event.name} {event.city or ''} {event.theme or ''}".lower()
                if filters["search"] not in searchable:
                    continue

            # Type filter
            if filters["types"] and event.type not in filters["types"]:
                continue

            # Time filter
            if filters["time"]:
                if filters["time"] == "past":
                    if event.start_date and event.start_date >= now:
                        continue
                else:
                    days = int(filters["time"])
                    cutoff = now + timedelta(days=days)
                    if event.start_date and (event.start_date < now or event.start_date > cutoff):
                        continue

            # Open call filter
            if filters["open_call_only"] and not event.has_open_call:
                continue

            filtered.append(event)
            if event.has_open_call:
                open_call_count += 1

        self._filtered = filtered
        total_open_calls = sum(1 for e in self._events if e.has_open_call)
        self.filter_panel.set_results_count(len(filtered), len(self._events), total_open_calls)
        self._populate_table(filtered)

    def _populate_table(self, events: list[Event]) -> None:
        """Populate the table with events."""
        self.table.setRowCount(len(events))

        for row, event in enumerate(events):
            # Urgency indicator (column 0)
            urgency = get_event_urgency(event)
            urgency_item = QTableWidgetItem()
            urgency_color = get_urgency_color(urgency)
            urgency_item.setBackground(QColor(urgency_color))
            urgency_item.setFlags(urgency_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, urgency_item)

            # Name (column 1)
            name_item = QTableWidgetItem(event.name)
            name_item.setData(Qt.ItemDataRole.UserRole, event.id)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, name_item)

            # Type (column 2)
            type_text = event.type.replace("_", " ").title() if event.type else ""
            type_item = QTableWidgetItem(type_text)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, type_item)

            # Dates (column 3)
            if event.start_date:
                if event.end_date:
                    dates = f"{event.start_date.strftime('%b %d')} - {event.end_date.strftime('%b %d')}"
                else:
                    dates = event.start_date.strftime("%b %d, %Y")
            else:
                dates = "TBD"
            dates_item = QTableWidgetItem(dates)
            dates_item.setFlags(dates_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, dates_item)

            # Location (column 4)
            location = event.city or ""
            if event.country:
                location = f"{location}, {event.country}" if location else event.country
            location_item = QTableWidgetItem(location)
            location_item.setFlags(location_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, location_item)

            # Open Call (column 5)
            open_call_text = "Yes" if event.has_open_call else "—"
            open_call_item = QTableWidgetItem(open_call_text)
            open_call_item.setFlags(open_call_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if event.has_open_call:
                open_call_item.setForeground(QColor(ACCENT_PRIMARY))
            self.table.setItem(row, 5, open_call_item)

    def _on_selection_changed(self) -> None:
        """Handle table selection change."""
        selected = self.table.selectedItems()
        if not selected:
            return

        row = selected[0].row()
        id_item = self.table.item(row, 1)
        if id_item:
            event_id = id_item.data(Qt.ItemDataRole.UserRole)
            self._selected_id = event_id
            self._show_details(event_id)
            self.event_selected.emit(event_id)

    def _show_details(self, event_id: int) -> None:
        """Show details for selected event."""
        with session_scope() as session:
            repo = EventRepository(session)
            event = repo.get_by_id(event_id)

            if event:
                self.detail_panel.show_event(event)

    def _open_website(self) -> None:
        """Open event website."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = EventRepository(session)
            event = repo.get_by_id(self._selected_id)
            if event and event.website:
                webbrowser.open(event.website)

    def _view_open_call(self) -> None:
        """View the open call for this event."""
        if self._selected_id:
            self.view_open_call_requested.emit(self._selected_id)

    def _track_event(self) -> None:
        """Track the selected event."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = EventRepository(session)
            event = repo.get_by_id(self._selected_id)
            if event:
                event.status = "tracked"
                repo.update(event)

        ToastManager.show_success("Event tracked!")
        self.refresh()

    def _archive_event(self) -> None:
        """Archive the selected event."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = EventRepository(session)
            event = repo.get_by_id(self._selected_id)
            if event:
                event.status = "archived"
                repo.update(event)

        ToastManager.show_info("Event archived")
        self.refresh()

    def filter_by_institution(self, institution_id: int) -> None:
        """Filter to show events for a specific institution."""
        with session_scope() as session:
            repo = EventRepository(session)
            self._events = repo.get_by_institution(institution_id)

        self._apply_filters()
