# PRD-010: Entity UI Views

## Overview
Add dedicated UI views for each entity type: Institutions, Events, Contacts, and Partnerships.

## Problem Statement

Currently, the UI has three main views:
- Opportunities View
- Applications View
- Sources View

After PRD-008/009, we have new entity types that need their own views:
- **Institutions** (museums, galleries, art centers) - Need location info, contact details, relationship to events
- **Events** (festivals, biennales, conferences) - Need date displays, recurring info, open call links
- **Contacts** (curators, gallerists) - Need contact info, social links, interaction history
- **Partnerships** (tech residencies, brand collabs) - Need application tracking

## Goals
1. Create dedicated view for each entity type
2. Add entity type tabs to main window
3. Show entity-appropriate fields in each view
4. Enable cross-entity navigation (Institution → its Events)
5. Update research panel to show entity type being researched

## Technical Requirements

### 1. Main Window Tab Structure

Update `curator_agent/ui/main_window.py`:

```python
class MainWindow(QMainWindow):
    def _setup_ui(self) -> None:
        # ...

        # Main content tabs
        self.content_tabs = QTabWidget()

        # Entity views
        self.opportunities_view = OpportunitiesView()
        self.institutions_view = InstitutionsView()
        self.events_view = EventsView()
        self.contacts_view = ContactsView()
        self.partnerships_view = PartnershipsView()
        self.applications_view = ApplicationsView()
        self.sources_view = SourcesView()

        # Add tabs with icons
        self.content_tabs.addTab(self.opportunities_view, "Opportunities")
        self.content_tabs.addTab(self.institutions_view, "Institutions")
        self.content_tabs.addTab(self.events_view, "Events")
        self.content_tabs.addTab(self.contacts_view, "Contacts")
        self.content_tabs.addTab(self.partnerships_view, "Partnerships")
        self.content_tabs.addTab(self.applications_view, "Applications")
        self.content_tabs.addTab(self.sources_view, "Sources")

        # ...
```

### 2. Institutions View

Create `curator_agent/ui/views/institutions_view.py`:

```python
"""View for managing institutions (museums, galleries, art centers)."""

from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableView, QPushButton,
    QComboBox, QLineEdit, QLabel, QHeaderView, QMenu, QSplitter,
    QGroupBox, QFormLayout, QTextEdit
)
from PySide6.QtCore import Qt, Signal, QSortFilterProxyModel
from PySide6.QtGui import QAction

from curator_agent.core.database import session_scope
from curator_agent.core.repositories.institutions import InstitutionRepository
from curator_agent.ui.models.institution_model import InstitutionTableModel


class InstitutionsView(QWidget):
    """View for browsing and managing institutions."""

    institution_selected = Signal(int)  # institution_id

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._setup_ui()
        self._load_data()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Toolbar
        toolbar = QHBoxLayout()

        # Type filter
        toolbar.addWidget(QLabel("Type:"))
        self.type_filter = QComboBox()
        self.type_filter.addItems([
            "All Types",
            "Museum",
            "Gallery",
            "Art Center",
            "Cultural Center"
        ])
        self.type_filter.currentIndexChanged.connect(self._apply_filters)
        toolbar.addWidget(self.type_filter)

        # Country filter
        toolbar.addWidget(QLabel("Country:"))
        self.country_filter = QComboBox()
        self.country_filter.addItem("All Countries")
        # Populated dynamically
        self.country_filter.currentIndexChanged.connect(self._apply_filters)
        toolbar.addWidget(self.country_filter)

        # Search
        toolbar.addWidget(QLabel("Search:"))
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search institutions...")
        self.search_box.textChanged.connect(self._apply_filters)
        toolbar.addWidget(self.search_box)

        toolbar.addStretch()

        # Add button
        self.add_btn = QPushButton("Add Institution")
        self.add_btn.clicked.connect(self._add_institution)
        toolbar.addWidget(self.add_btn)

        layout.addLayout(toolbar)

        # Splitter for table and detail panel
        splitter = QSplitter(Qt.Horizontal)

        # Table
        self.table = QTableView()
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.table)

        # Detail panel
        detail_widget = QWidget()
        detail_layout = QVBoxLayout(detail_widget)

        # Basic info
        info_group = QGroupBox("Institution Details")
        info_layout = QFormLayout(info_group)

        self.detail_name = QLabel()
        self.detail_name.setStyleSheet("font-weight: bold; font-size: 14px;")
        info_layout.addRow("Name:", self.detail_name)

        self.detail_type = QLabel()
        info_layout.addRow("Type:", self.detail_type)

        self.detail_location = QLabel()
        info_layout.addRow("Location:", self.detail_location)

        self.detail_website = QLabel()
        self.detail_website.setOpenExternalLinks(True)
        info_layout.addRow("Website:", self.detail_website)

        detail_layout.addWidget(info_group)

        # Description
        desc_group = QGroupBox("Description")
        desc_layout = QVBoxLayout(desc_group)
        self.detail_description = QTextEdit()
        self.detail_description.setReadOnly(True)
        self.detail_description.setMaximumHeight(100)
        desc_layout.addWidget(self.detail_description)
        detail_layout.addWidget(desc_group)

        # Related entities
        related_group = QGroupBox("Related")
        related_layout = QVBoxLayout(related_group)

        self.events_link = QPushButton("View Events (0)")
        self.events_link.clicked.connect(self._view_events)
        related_layout.addWidget(self.events_link)

        self.contacts_link = QPushButton("View Contacts (0)")
        self.contacts_link.clicked.connect(self._view_contacts)
        related_layout.addWidget(self.contacts_link)

        self.opportunities_link = QPushButton("View Opportunities (0)")
        self.opportunities_link.clicked.connect(self._view_opportunities)
        related_layout.addWidget(self.opportunities_link)

        detail_layout.addWidget(related_group)
        detail_layout.addStretch()

        splitter.addWidget(detail_widget)
        splitter.setSizes([600, 300])

        layout.addWidget(splitter)

        # Status bar
        self.status_label = QLabel("0 institutions")
        layout.addWidget(self.status_label)

    def _load_data(self) -> None:
        """Load institutions from database."""
        with session_scope() as session:
            repo = InstitutionRepository(session)
            institutions = repo.get_all()

            self.model = InstitutionTableModel(institutions)
            self.proxy_model = QSortFilterProxyModel()
            self.proxy_model.setSourceModel(self.model)
            self.proxy_model.setFilterCaseSensitivity(Qt.CaseInsensitive)

            self.table.setModel(self.proxy_model)
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

            # Populate country filter
            countries = set(i.country for i in institutions if i.country)
            self.country_filter.addItems(sorted(countries))

            self._update_status()

    def _apply_filters(self) -> None:
        """Apply current filters."""
        # Filter logic
        ...

    def _on_selection_changed(self) -> None:
        """Handle selection change."""
        indexes = self.table.selectionModel().selectedRows()
        if indexes:
            # Update detail panel
            ...

    def _show_context_menu(self, pos) -> None:
        """Show context menu."""
        menu = QMenu(self)
        menu.addAction("Open Website", self._open_website)
        menu.addAction("View Events", self._view_events)
        menu.addAction("View Contacts", self._view_contacts)
        menu.addSeparator()
        menu.addAction("Edit", self._edit_institution)
        menu.addAction("Archive", self._archive_institution)
        menu.exec_(self.table.mapToGlobal(pos))

    # ... other methods
```

### 3. Events View

Create `curator_agent/ui/views/events_view.py`:

```python
"""View for managing events (festivals, biennales, conferences)."""

class EventsView(QWidget):
    """View for browsing and managing events."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._setup_ui()
        self._load_data()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Toolbar with filters
        toolbar = QHBoxLayout()

        # Type filter
        self.type_filter = QComboBox()
        self.type_filter.addItems([
            "All Events",
            "Festival",
            "Biennale",
            "Conference",
            "Fair"
        ])
        toolbar.addWidget(self.type_filter)

        # Date filter
        self.date_filter = QComboBox()
        self.date_filter.addItems([
            "All Dates",
            "Upcoming (30 days)",
            "This Quarter",
            "This Year",
            "Past Events"
        ])
        toolbar.addWidget(self.date_filter)

        # Has open call filter
        self.open_call_filter = QCheckBox("Has Open Call")
        toolbar.addWidget(self.open_call_filter)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Calendar view toggle
        view_toggle = QHBoxLayout()
        self.list_view_btn = QPushButton("List")
        self.calendar_view_btn = QPushButton("Calendar")
        view_toggle.addWidget(self.list_view_btn)
        view_toggle.addWidget(self.calendar_view_btn)
        view_toggle.addStretch()
        layout.addLayout(view_toggle)

        # Stacked widget for list/calendar
        self.view_stack = QStackedWidget()

        # List view
        self.table = QTableView()
        # ... table setup
        self.view_stack.addWidget(self.table)

        # Calendar view (optional enhancement)
        self.calendar = QCalendarWidget()
        self.view_stack.addWidget(self.calendar)

        layout.addWidget(self.view_stack)

        # Detail panel with event-specific fields
        detail = QGroupBox("Event Details")
        detail_layout = QFormLayout(detail)

        self.detail_name = QLabel()
        detail_layout.addRow("Name:", self.detail_name)

        self.detail_dates = QLabel()  # "March 15-20, 2026"
        detail_layout.addRow("Dates:", self.detail_dates)

        self.detail_venue = QLabel()
        detail_layout.addRow("Venue:", self.detail_venue)

        self.detail_edition = QLabel()  # "15th Edition"
        detail_layout.addRow("Edition:", self.detail_edition)

        self.detail_theme = QLabel()
        detail_layout.addRow("Theme:", self.detail_theme)

        # Open call info
        self.open_call_info = QGroupBox("Open Call")
        oc_layout = QFormLayout(self.open_call_info)
        self.oc_deadline = QLabel()
        oc_layout.addRow("Deadline:", self.oc_deadline)
        self.oc_apply_btn = QPushButton("View Open Call")
        oc_layout.addRow(self.oc_apply_btn)

        layout.addWidget(detail)
        layout.addWidget(self.open_call_info)
```

### 4. Contacts View

Create `curator_agent/ui/views/contacts_view.py`:

```python
"""View for managing contacts (curators, gallerists, critics)."""

class ContactsView(QWidget):
    """View for browsing and managing contacts."""

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Toolbar
        toolbar = QHBoxLayout()

        # Role filter
        self.role_filter = QComboBox()
        self.role_filter.addItems([
            "All Roles",
            "Curator",
            "Director",
            "Gallerist",
            "Critic",
            "Artist"
        ])
        toolbar.addWidget(self.role_filter)

        # Status filter
        self.status_filter = QComboBox()
        self.status_filter.addItems([
            "All Status",
            "New",
            "Researched",
            "Contacted",
            "Met",
            "Ongoing"
        ])
        toolbar.addWidget(self.status_filter)

        toolbar.addStretch()

        self.add_btn = QPushButton("Add Contact")
        toolbar.addWidget(self.add_btn)

        layout.addLayout(toolbar)

        # Table with contact-specific columns
        self.table = QTableView()
        # Columns: Name, Role, Organization, Location, Last Contact, Status
        layout.addWidget(self.table)

        # Detail panel with contact info
        detail = QGroupBox("Contact Details")
        detail_layout = QFormLayout(detail)

        self.detail_name = QLabel()
        detail_layout.addRow("Name:", self.detail_name)

        self.detail_role = QLabel()
        detail_layout.addRow("Role:", self.detail_role)

        self.detail_org = QLabel()
        detail_layout.addRow("Organization:", self.detail_org)

        # Contact info
        contact_group = QGroupBox("Contact Info")
        contact_layout = QFormLayout(contact_group)

        self.detail_email = QLabel()
        self.detail_email.setTextInteractionFlags(Qt.TextSelectableByMouse)
        contact_layout.addRow("Email:", self.detail_email)

        self.detail_phone = QLabel()
        contact_layout.addRow("Phone:", self.detail_phone)

        self.detail_website = QLabel()
        self.detail_website.setOpenExternalLinks(True)
        contact_layout.addRow("Website:", self.detail_website)

        # Social links
        social_group = QGroupBox("Social")
        social_layout = QHBoxLayout(social_group)
        self.linkedin_btn = QPushButton("LinkedIn")
        self.instagram_btn = QPushButton("Instagram")
        self.twitter_btn = QPushButton("Twitter")
        social_layout.addWidget(self.linkedin_btn)
        social_layout.addWidget(self.instagram_btn)
        social_layout.addWidget(self.twitter_btn)

        # Interaction history
        history_group = QGroupBox("Interaction History")
        history_layout = QVBoxLayout(history_group)
        self.add_interaction_btn = QPushButton("Log Interaction")
        self.interaction_list = QListWidget()
        history_layout.addWidget(self.add_interaction_btn)
        history_layout.addWidget(self.interaction_list)

        layout.addWidget(detail)
        layout.addWidget(contact_group)
        layout.addWidget(social_group)
        layout.addWidget(history_group)
```

### 5. Partnerships View

Create `curator_agent/ui/views/partnerships_view.py`:

```python
"""View for managing partnerships (tech residencies, brand collaborations)."""

class PartnershipsView(QWidget):
    """View for browsing and managing partnerships."""

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Toolbar
        toolbar = QHBoxLayout()

        # Type filter
        self.type_filter = QComboBox()
        self.type_filter.addItems([
            "All Types",
            "Tech Residency",
            "Brand Collaboration",
            "Research Lab",
            "Innovation Program"
        ])
        toolbar.addWidget(self.type_filter)

        # Status filter
        self.status_filter = QComboBox()
        self.status_filter.addItems([
            "All Status",
            "New",
            "Researched",
            "Applied",
            "Active",
            "Completed"
        ])
        toolbar.addWidget(self.status_filter)

        # Has deadline filter
        self.deadline_filter = QCheckBox("Has Deadline")
        toolbar.addWidget(self.deadline_filter)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Table
        self.table = QTableView()
        # Columns: Name, Organization, Type, Deadline, Status, Relevance
        layout.addWidget(self.table)

        # Detail panel
        detail = QGroupBox("Partnership Details")
        detail_layout = QFormLayout(detail)

        self.detail_name = QLabel()
        detail_layout.addRow("Name:", self.detail_name)

        self.detail_org = QLabel()
        detail_layout.addRow("Organization:", self.detail_org)

        self.detail_type = QLabel()
        detail_layout.addRow("Type:", self.detail_type)

        self.detail_deadline = QLabel()
        detail_layout.addRow("Deadline:", self.detail_deadline)

        # Benefits
        benefits_group = QGroupBox("Benefits")
        benefits_layout = QVBoxLayout(benefits_group)
        self.benefits_list = QListWidget()
        benefits_layout.addWidget(self.benefits_list)

        # Application
        apply_group = QGroupBox("Application")
        apply_layout = QVBoxLayout(apply_group)
        self.apply_btn = QPushButton("Apply / Track Application")
        apply_layout.addWidget(self.apply_btn)

        layout.addWidget(detail)
        layout.addWidget(benefits_group)
        layout.addWidget(apply_group)
```

### 6. Table Models

Create models for each entity type in `curator_agent/ui/models/`:

```python
# institution_model.py
class InstitutionTableModel(QAbstractTableModel):
    COLUMNS = ["Name", "Type", "City", "Country", "Relevance", "Status"]

    def __init__(self, institutions: list[Institution]):
        super().__init__()
        self._data = institutions

    def rowCount(self, parent=None) -> int:
        return len(self._data)

    def columnCount(self, parent=None) -> int:
        return len(self.COLUMNS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        institution = self._data[index.row()]
        col = index.column()

        if role == Qt.DisplayRole:
            if col == 0:
                return institution.name
            elif col == 1:
                return institution.type.replace("_", " ").title()
            elif col == 2:
                return institution.city or ""
            elif col == 3:
                return institution.country or ""
            elif col == 4:
                return f"{institution.relevance_score:.0%}"
            elif col == 5:
                return institution.status.title()

        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.COLUMNS[section]
        return None
```

### 7. Update Research Panel

Show entity type in research progress:

```python
# In research_panel.py
def _on_category_complete(self, category: str, stats: dict) -> None:
    """Handle category completion."""
    from curator_agent.research.entity_router import get_entity_type

    entity_type = get_entity_type(category).value

    if "error" in stats:
        self.results_text.append(f"❌ {category} ({entity_type}): {stats['error']}")
    else:
        self.results_text.append(
            f"✅ {category} → {entity_type}: {stats['added']} added, "
            f"{stats['duplicates']} duplicates"
        )
```

## File Structure

```
curator_agent/ui/
├── views/
│   ├── __init__.py
│   ├── opportunities_view.py  (existing)
│   ├── institutions_view.py   (NEW)
│   ├── events_view.py         (NEW)
│   ├── contacts_view.py       (NEW)
│   ├── partnerships_view.py   (NEW)
│   ├── applications_view.py   (existing)
│   └── sources_view.py        (existing)
├── models/
│   ├── __init__.py
│   ├── opportunity_model.py   (existing)
│   ├── institution_model.py   (NEW)
│   ├── event_model.py         (NEW)
│   ├── contact_model.py       (NEW)
│   └── partnership_model.py   (NEW)
└── main_window.py             (update)
```

## Acceptance Criteria
- [ ] Institutions view with all required fields
- [ ] Events view with date filtering and calendar option
- [ ] Contacts view with contact info and interaction history
- [ ] Partnerships view with application tracking
- [ ] Main window tabs for all entity types
- [ ] Cross-entity navigation (Institution → Events)
- [ ] Research panel shows entity type
- [ ] All views have filtering capabilities
- [ ] Context menus for common actions
- [ ] Detail panels for each entity type

## Dependencies
- PRD-001 (exceptions) - COMPLETED
- PRD-006 (UI completion) - Partial overlap
- PRD-008 (entity models) - Required
- PRD-009 (research integration) - Required

## Conflicts/Considerations
- **PRD-006**: Some UI work overlaps; coordinate to avoid duplication
- Import/Export dialogs should support new entity types

## Estimated Scope
- Files to modify: 2 (main_window.py, research_panel.py)
- New files: 9 (4 views + 4 models + 1 __init__)
- Lines of code: ~1200
