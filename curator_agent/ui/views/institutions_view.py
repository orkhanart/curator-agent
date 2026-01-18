"""View for managing institutions (museums, galleries, art centers).

Design System Reference: tasks/prd-ui-redesign.md

Redesigned with:
- Pill toggle buttons for filters
- Modern styled detail panel
- Toast notifications for actions
- Consistent spacing and colors
"""

import webbrowser
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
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
from curator_agent.core.models import Institution
from curator_agent.core.repositories.institutions import InstitutionRepository
from curator_agent.ui.components import (
    IconButton,
    PillButtonGroup,
    RelevanceBar,
    ToastManager,
    TypeBadge,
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
)
from curator_agent.ui.styles.spacing import (
    HEIGHT_TABLE_ROW,
    RADIUS_MD,
    SPACE_SM,
    SPACE_MD,
    SPACE_LG,
)
from curator_agent.ui.styles.typography import title_md, body, caption


class InstitutionFilterPanel(QFrame):
    """Filter panel for institutions."""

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
        self.search_input.setPlaceholderText("Search institutions...")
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
                ("museum", "Museum"),
                ("gallery", "Gallery"),
                ("art_center", "Art Center"),
                ("foundation", "Foundation"),
                ("biennial", "Biennial"),
                ("residency", "Residency"),
            ],
            exclusive=False,
        )
        for btn in self.type_pills._buttons.values():
            btn.setChecked(True)
        self.type_pills.selection_changed.connect(self._on_filter_change)
        type_layout.addWidget(self.type_pills)
        layout.addWidget(type_group)

        # Status filters
        status_group = QGroupBox("STATUS")
        status_layout = QVBoxLayout(status_group)
        status_layout.setContentsMargins(0, 0, 0, 0)

        self.status_pills = PillButtonGroup(
            options=[
                ("all", "All"),
                ("new", "New"),
                ("tracked", "Tracked"),
                ("contacted", "Contacted"),
                ("archived", "Archived"),
            ],
            exclusive=True,
        )
        self.status_pills.selection_changed.connect(self._on_filter_change)
        status_layout.addWidget(self.status_pills)
        layout.addWidget(status_group)

        # Country filter (dynamic, will be populated)
        country_group = QGroupBox("REGION")
        country_layout = QVBoxLayout(country_group)
        country_layout.setContentsMargins(0, 0, 0, 0)

        self.country_pills = PillButtonGroup(
            options=[("all", "All")],
            exclusive=True,
        )
        self.country_pills.selection_changed.connect(self._on_filter_change)
        country_layout.addWidget(self.country_pills)
        layout.addWidget(country_group)

        # Results count
        layout.addStretch()

        self.results_label = QLabel("Showing 0 institutions")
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

    def update_countries(self, countries: list[str]) -> None:
        """Update country filter options."""
        options = [("all", "All")]
        for country in sorted(countries)[:10]:  # Limit to top 10
            options.append((country, country))
        self.country_pills.update_options(options)

    def get_filters(self) -> dict:
        """Get current filter values."""
        selected_types = self.type_pills.get_selected()
        if not selected_types or "all" in (selected_types if isinstance(selected_types, list) else [selected_types]):
            selected_types = None

        status = self.status_pills.get_selected()
        country = self.country_pills.get_selected()

        return {
            "search": self.search_input.text().lower(),
            "types": selected_types if isinstance(selected_types, list) else ([selected_types] if selected_types else None),
            "status": None if status == "all" else status,
            "country": None if country == "all" else country,
        }

    def set_results_count(self, showing: int, total: int) -> None:
        """Update results count label."""
        if showing == total:
            self.results_label.setText(f"Showing {total} institutions")
        else:
            self.results_label.setText(f"Showing {showing} of {total} institutions")


class InstitutionDetailPanel(QFrame):
    """Detail panel for institutions."""

    view_events_requested = Signal()
    view_contacts_requested = Signal()
    view_opportunities_requested = Signal()
    open_website_requested = Signal()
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
        self.title_label = QLabel("Select an institution")
        self.title_label.setFont(title_md())
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(self.title_label)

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

        # Relevance row
        relevance_row = QHBoxLayout()
        relevance_icon = QLabel("🎯")
        relevance_icon.setStyleSheet("background: transparent;")
        relevance_row.addWidget(relevance_icon)
        self.relevance_bar = RelevanceBar(value=0, show_label=True)
        relevance_row.addWidget(self.relevance_bar, 1)
        metadata_layout.addLayout(relevance_row)

        layout.addWidget(self.metadata_card)

        # Description
        self.description_edit = QTextEdit()
        self.description_edit.setReadOnly(True)
        self.description_edit.setMaximumHeight(120)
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

        # Related entities section
        related_frame = QFrame()
        related_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        related_layout = QVBoxLayout(related_frame)
        related_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        related_layout.setSpacing(SPACE_SM)

        related_header = QLabel("Related")
        related_header.setFont(caption())
        related_header.setStyleSheet(f"color: {TEXT_TERTIARY}; background: transparent;")
        related_layout.addWidget(related_header)

        self.events_btn = IconButton("📅 Events (0)", variant="ghost")
        self.events_btn.clicked.connect(self.view_events_requested.emit)
        related_layout.addWidget(self.events_btn)

        self.contacts_btn = IconButton("👤 Contacts (0)", variant="ghost")
        self.contacts_btn.clicked.connect(self.view_contacts_requested.emit)
        related_layout.addWidget(self.contacts_btn)

        self.opportunities_btn = IconButton("🎯 Opportunities (0)", variant="ghost")
        self.opportunities_btn.clicked.connect(self.view_opportunities_requested.emit)
        related_layout.addWidget(self.opportunities_btn)

        layout.addWidget(related_frame)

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
        self.title_label.setText("Select an institution")
        self.location_label.setText("—")
        self.website_label.setText("—")
        self.relevance_bar.set_value(0)
        self.description_edit.setText("")
        self.events_btn.setText("📅 Events (0)")
        self.contacts_btn.setText("👤 Contacts (0)")
        self.opportunities_btn.setText("🎯 Opportunities (0)")

    def show_institution(self, inst: Institution, event_count: int = 0, contact_count: int = 0, opp_count: int = 0) -> None:
        """Display institution details."""
        # Type badge
        if inst.type:
            self.type_badge.set_type(inst.type)
            self.type_badge.show()
        else:
            self.type_badge.hide()

        # Title
        self.title_label.setText(inst.name)

        # Location
        location_parts = []
        if inst.city:
            location_parts.append(inst.city)
        if inst.country:
            location_parts.append(inst.country)
        self.location_label.setText(", ".join(location_parts) if location_parts else "—")

        # Website
        if inst.website:
            display_url = inst.website.replace("https://", "").replace("http://", "")[:40]
            self.website_label.setText(f"{display_url}...")
        else:
            self.website_label.setText("—")

        # Relevance
        self.relevance_bar.set_value(int(inst.relevance_score * 100))

        # Description
        self.description_edit.setText(inst.description or "No description available.")

        # Related counts
        self.events_btn.setText(f"📅 Events ({event_count})")
        self.contacts_btn.setText(f"👤 Contacts ({contact_count})")
        self.opportunities_btn.setText(f"🎯 Opportunities ({opp_count})")


class InstitutionsView(QWidget):
    """View for browsing and managing institutions."""

    institution_selected = Signal(int)
    view_events_requested = Signal(int)
    view_contacts_requested = Signal(int)
    view_opportunities_requested = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._institutions: list[Institution] = []
        self._filtered: list[Institution] = []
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
        self.filter_panel = InstitutionFilterPanel()
        self.filter_panel.filters_changed.connect(self._apply_filters)
        self.filter_panel.setMinimumWidth(200)
        self.filter_panel.setMaximumWidth(320)
        splitter.addWidget(self.filter_panel)

        # Center panel: Table
        self.table = self._create_table()
        splitter.addWidget(self.table)

        # Right panel: Details
        self.detail_panel = InstitutionDetailPanel()
        self.detail_panel.open_website_requested.connect(self._open_website)
        self.detail_panel.view_events_requested.connect(self._view_events)
        self.detail_panel.view_contacts_requested.connect(self._view_contacts)
        self.detail_panel.view_opportunities_requested.connect(self._view_opportunities)
        self.detail_panel.track_clicked.connect(self._track_institution)
        self.detail_panel.archive_clicked.connect(self._archive_institution)
        self.detail_panel.setMinimumWidth(280)
        self.detail_panel.setMaximumWidth(400)
        splitter.addWidget(self.detail_panel)

        # Set splitter sizes
        splitter.setSizes([240, 600, 320])

    def _create_table(self) -> QTableWidget:
        """Create the institutions table."""
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels([
            "Name", "Type", "Location", "Relevance", "Status"
        ])

        # Configure header
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # Name
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # Type
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)  # Location
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Relevance
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Status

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
            repo = InstitutionRepository(session)
            self._institutions = repo.get_all()

            # Update country filter
            countries = set(i.country for i in self._institutions if i.country)
            self.filter_panel.update_countries(list(countries))

        self._apply_filters()

    def _apply_filters(self) -> None:
        """Apply filters and update table."""
        filters = self.filter_panel.get_filters()

        filtered = []
        for inst in self._institutions:
            # Search filter
            if filters["search"]:
                searchable = f"{inst.name} {inst.city or ''} {inst.description or ''}".lower()
                if filters["search"] not in searchable:
                    continue

            # Type filter
            if filters["types"] and inst.type not in filters["types"]:
                continue

            # Status filter
            if filters["status"] and inst.status != filters["status"]:
                continue

            # Country filter
            if filters["country"] and inst.country != filters["country"]:
                continue

            filtered.append(inst)

        self._filtered = filtered
        self.filter_panel.set_results_count(len(filtered), len(self._institutions))
        self._populate_table(filtered)

    def _populate_table(self, institutions: list[Institution]) -> None:
        """Populate the table with institutions."""
        self.table.setRowCount(len(institutions))

        for row, inst in enumerate(institutions):
            # Name (column 0)
            name_item = QTableWidgetItem(inst.name)
            name_item.setData(Qt.ItemDataRole.UserRole, inst.id)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, name_item)

            # Type (column 1)
            type_text = inst.type.replace("_", " ").title() if inst.type else ""
            type_item = QTableWidgetItem(type_text)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, type_item)

            # Location (column 2)
            location_parts = []
            if inst.city:
                location_parts.append(inst.city)
            if inst.country:
                location_parts.append(inst.country)
            location_item = QTableWidgetItem(", ".join(location_parts))
            location_item.setFlags(location_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, location_item)

            # Relevance (column 3)
            relevance_text = f"{inst.relevance_score:.0%}"
            relevance_item = QTableWidgetItem(relevance_text)
            relevance_item.setFlags(relevance_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, relevance_item)

            # Status (column 4)
            status_text = inst.status.title() if inst.status else "New"
            status_item = QTableWidgetItem(status_text)
            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, status_item)

    def _on_selection_changed(self) -> None:
        """Handle table selection change."""
        selected = self.table.selectedItems()
        if not selected:
            return

        row = selected[0].row()
        id_item = self.table.item(row, 0)
        if id_item:
            inst_id = id_item.data(Qt.ItemDataRole.UserRole)
            self._selected_id = inst_id
            self._show_details(inst_id)
            self.institution_selected.emit(inst_id)

    def _show_details(self, inst_id: int) -> None:
        """Show details for selected institution."""
        with session_scope() as session:
            repo = InstitutionRepository(session)
            inst = repo.get_by_id(inst_id)

            if inst:
                # Get related counts
                from curator_agent.core.repositories.contacts import ContactRepository
                from curator_agent.core.repositories.events import EventRepository
                from curator_agent.core.repositories.opportunities import OpportunityRepository

                event_repo = EventRepository(session)
                events = event_repo.get_by_institution(inst_id)

                contact_repo = ContactRepository(session)
                contacts = contact_repo.get_by_institution(inst_id)

                opp_repo = OpportunityRepository(session)
                opps = opp_repo.get_by_institution(inst_id)

                self.detail_panel.show_institution(inst, len(events), len(contacts), len(opps))

    def _open_website(self) -> None:
        """Open institution website."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = InstitutionRepository(session)
            inst = repo.get_by_id(self._selected_id)
            if inst and inst.website:
                webbrowser.open(inst.website)

    def _view_events(self) -> None:
        """View events for this institution."""
        if self._selected_id:
            self.view_events_requested.emit(self._selected_id)

    def _view_contacts(self) -> None:
        """View contacts for this institution."""
        if self._selected_id:
            self.view_contacts_requested.emit(self._selected_id)

    def _view_opportunities(self) -> None:
        """View opportunities for this institution."""
        if self._selected_id:
            self.view_opportunities_requested.emit(self._selected_id)

    def _track_institution(self) -> None:
        """Track the selected institution."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = InstitutionRepository(session)
            inst = repo.get_by_id(self._selected_id)
            if inst:
                inst.status = "tracked"
                repo.update(inst)

        ToastManager.show_success("Institution tracked!")
        self.refresh()

    def _archive_institution(self) -> None:
        """Archive the selected institution."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = InstitutionRepository(session)
            inst = repo.get_by_id(self._selected_id)
            if inst:
                inst.status = "archived"
                repo.update(inst)

        ToastManager.show_info("Institution archived")
        self.refresh()

    def filter_by_institution(self, institution_id: int) -> None:
        """Filter to show a specific institution (legacy compatibility)."""
        # Clear filters and select the institution
        self.filter_panel.search_input.clear()
        self._apply_filters()

        # Find and select the institution in the table
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == institution_id:
                self.table.selectRow(row)
                break
