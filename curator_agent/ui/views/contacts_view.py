"""View for managing contacts (curators, gallerists, critics).

Design System Reference: tasks/prd-ui-redesign.md

Redesigned with:
- Pill toggle buttons for filters
- Modern styled detail panel
- Toast notifications for actions
- Social media buttons styled
- Consistent spacing and colors
"""

import webbrowser
from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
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
from curator_agent.core.models import Contact
from curator_agent.core.repositories.contacts import ContactRepository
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


class InteractionDialog(QDialog):
    """Dialog for logging interactions with a contact."""

    def __init__(self, contact_name: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Log Interaction - {contact_name}")
        self.setMinimumWidth(400)
        self.setMinimumHeight(250)

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BG_SECONDARY};
            }}
            QLabel {{
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
            QTextEdit {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: 6px;
                padding: 12px;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
            QTextEdit:focus {{
                border-color: {ACCENT_PRIMARY};
            }}
            QPushButton {{
                padding: 8px 16px;
                border-radius: 6px;
                font-size: 13px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        layout.setSpacing(SPACE_MD)

        # Notes input
        label = QLabel("Notes:")
        label.setStyleSheet(f"color: {TEXT_TERTIARY}; font-size: 11px; font-weight: 500;")
        layout.addWidget(label)

        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("Describe the interaction...")
        layout.addWidget(self.notes_input)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_notes(self) -> str:
        """Get the interaction notes."""
        return self.notes_input.toPlainText()


class ContactFilterPanel(QFrame):
    """Filter panel for contacts."""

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
        self.search_input.setPlaceholderText("Search contacts...")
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

        # Role filters
        role_group = QGroupBox("ROLE")
        role_layout = QVBoxLayout(role_group)
        role_layout.setContentsMargins(0, 0, 0, 0)

        self.role_pills = PillButtonGroup(
            options=[
                ("all", "All"),
                ("curator", "Curator"),
                ("gallerist", "Gallerist"),
                ("critic", "Critic"),
                ("collector", "Collector"),
                ("artist", "Artist"),
                ("director", "Director"),
            ],
            exclusive=False,
        )
        for btn in self.role_pills._buttons.values():
            btn.setChecked(True)
        self.role_pills.selection_changed.connect(self._on_filter_change)
        role_layout.addWidget(self.role_pills)
        layout.addWidget(role_group)

        # Status filters
        status_group = QGroupBox("STATUS")
        status_layout = QVBoxLayout(status_group)
        status_layout.setContentsMargins(0, 0, 0, 0)

        self.status_pills = PillButtonGroup(
            options=[
                ("all", "All"),
                ("new", "New"),
                ("researched", "Researched"),
                ("contacted", "Contacted"),
                ("met", "Met"),
                ("ongoing", "Ongoing"),
            ],
            exclusive=True,
        )
        self.status_pills.selection_changed.connect(self._on_filter_change)
        status_layout.addWidget(self.status_pills)
        layout.addWidget(status_group)

        # Results count
        layout.addStretch()

        self.results_label = QLabel("Showing 0 contacts")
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

    def update_roles(self, roles: list[str]) -> None:
        """Update role filter options dynamically."""
        options = [("all", "All")]
        for role in sorted(roles):
            display_name = role.replace("_", " ").title()
            options.append((role, display_name))
        self.role_pills.update_options(options)

    def get_filters(self) -> dict:
        """Get current filter values."""
        selected_roles = self.role_pills.get_selected()
        if not selected_roles or "all" in (selected_roles if isinstance(selected_roles, list) else [selected_roles]):
            selected_roles = None

        status = self.status_pills.get_selected()

        return {
            "search": self.search_input.text().lower(),
            "roles": selected_roles if isinstance(selected_roles, list) else ([selected_roles] if selected_roles else None),
            "status": None if status == "all" else status,
        }

    def set_results_count(self, showing: int, total: int) -> None:
        """Update results count label."""
        if showing == total:
            self.results_label.setText(f"Showing {total} contacts")
        else:
            self.results_label.setText(f"Showing {showing} of {total} contacts")


class ContactDetailPanel(QFrame):
    """Detail panel for contacts."""

    open_website_requested = Signal()
    send_email_requested = Signal()
    log_interaction_requested = Signal()
    open_linkedin_requested = Signal()
    open_instagram_requested = Signal()
    open_twitter_requested = Signal()
    set_status_requested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("detailPanel")
        self._current_contact: Optional[Contact] = None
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

        # Role badge
        self.role_badge = TypeBadge("")
        layout.addWidget(self.role_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        # Name
        self.name_label = QLabel("Select a contact")
        self.name_label.setFont(title_md())
        self.name_label.setWordWrap(True)
        self.name_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(self.name_label)

        # Organization
        self.org_label = QLabel("")
        self.org_label.setFont(body())
        self.org_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(self.org_label)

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

        # Email row
        email_row = QHBoxLayout()
        email_icon = QLabel("✉️")
        email_icon.setStyleSheet("background: transparent;")
        email_row.addWidget(email_icon)
        self.email_label = QLabel("")
        self.email_label.setStyleSheet(f"color: {ACCENT_PRIMARY}; background: transparent;")
        self.email_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.email_label.mousePressEvent = lambda e: self.send_email_requested.emit()
        email_row.addWidget(self.email_label, 1)
        metadata_layout.addLayout(email_row)

        # Phone row
        self.phone_row_widget = QWidget()
        phone_row = QHBoxLayout(self.phone_row_widget)
        phone_row.setContentsMargins(0, 0, 0, 0)
        phone_icon = QLabel("📞")
        phone_icon.setStyleSheet("background: transparent;")
        phone_row.addWidget(phone_icon)
        self.phone_label = QLabel("")
        self.phone_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        phone_row.addWidget(self.phone_label, 1)
        metadata_layout.addWidget(self.phone_row_widget)

        # Website row
        self.website_row_widget = QWidget()
        website_row = QHBoxLayout(self.website_row_widget)
        website_row.setContentsMargins(0, 0, 0, 0)
        website_icon = QLabel("🔗")
        website_icon.setStyleSheet("background: transparent;")
        website_row.addWidget(website_icon)
        self.website_label = QLabel("")
        self.website_label.setStyleSheet(f"color: {ACCENT_PRIMARY}; background: transparent;")
        self.website_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.website_label.mousePressEvent = lambda e: self.open_website_requested.emit()
        website_row.addWidget(self.website_label, 1)
        metadata_layout.addWidget(self.website_row_widget)

        # Relevance row
        relevance_row = QHBoxLayout()
        relevance_icon = QLabel("🎯")
        relevance_icon.setStyleSheet("background: transparent;")
        relevance_row.addWidget(relevance_icon)
        self.relevance_bar = RelevanceBar(value=0, show_label=True)
        relevance_row.addWidget(self.relevance_bar, 1)
        metadata_layout.addLayout(relevance_row)

        layout.addWidget(self.metadata_card)

        # Social media buttons
        social_frame = QFrame()
        social_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        social_layout = QHBoxLayout(social_frame)
        social_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        social_layout.setSpacing(SPACE_SM)

        self.linkedin_btn = IconButton("LinkedIn", variant="ghost")
        self.linkedin_btn.clicked.connect(self.open_linkedin_requested.emit)
        social_layout.addWidget(self.linkedin_btn)

        self.instagram_btn = IconButton("Instagram", variant="ghost")
        self.instagram_btn.clicked.connect(self.open_instagram_requested.emit)
        social_layout.addWidget(self.instagram_btn)

        self.twitter_btn = IconButton("Twitter", variant="ghost")
        self.twitter_btn.clicked.connect(self.open_twitter_requested.emit)
        social_layout.addWidget(self.twitter_btn)

        layout.addWidget(social_frame)

        # Bio
        bio_frame = QFrame()
        bio_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        bio_layout = QVBoxLayout(bio_frame)
        bio_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)

        bio_header = QLabel("Bio")
        bio_header.setFont(caption())
        bio_header.setStyleSheet(f"color: {TEXT_TERTIARY}; background: transparent;")
        bio_layout.addWidget(bio_header)

        self.bio_edit = QTextEdit()
        self.bio_edit.setReadOnly(True)
        self.bio_edit.setMaximumHeight(60)
        self.bio_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                border: none;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
        """)
        bio_layout.addWidget(self.bio_edit)

        layout.addWidget(bio_frame)

        # Notes
        notes_frame = QFrame()
        notes_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        notes_layout = QVBoxLayout(notes_frame)
        notes_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)

        notes_header = QLabel("Notes")
        notes_header.setFont(caption())
        notes_header.setStyleSheet(f"color: {TEXT_TERTIARY}; background: transparent;")
        notes_layout.addWidget(notes_header)

        self.notes_edit = QTextEdit()
        self.notes_edit.setReadOnly(True)
        self.notes_edit.setMaximumHeight(60)
        self.notes_edit.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                border: none;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
        """)
        notes_layout.addWidget(self.notes_edit)

        layout.addWidget(notes_frame)

        # Action buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(SPACE_SM)

        self.log_btn = IconButton("📝 Log Interaction", variant="primary")
        self.log_btn.clicked.connect(self.log_interaction_requested.emit)
        button_layout.addWidget(self.log_btn)

        self.email_btn = IconButton("✉️ Email", variant="secondary")
        self.email_btn.clicked.connect(self.send_email_requested.emit)
        button_layout.addWidget(self.email_btn)

        layout.addLayout(button_layout)

        # Stretch
        layout.addStretch()

    def _clear(self) -> None:
        """Clear all fields to default state."""
        self._current_contact = None
        self.role_badge.hide()
        self.name_label.setText("Select a contact")
        self.org_label.setText("")
        self.location_label.setText("—")
        self.email_label.setText("—")
        self.phone_label.setText("—")
        self.phone_row_widget.hide()
        self.website_label.setText("—")
        self.website_row_widget.hide()
        self.relevance_bar.set_value(0)
        self.linkedin_btn.setEnabled(False)
        self.instagram_btn.setEnabled(False)
        self.twitter_btn.setEnabled(False)
        self.bio_edit.setText("")
        self.notes_edit.setText("")
        self.email_btn.setEnabled(False)

    def show_contact(self, contact: Contact) -> None:
        """Display contact details."""
        self._current_contact = contact

        # Role badge
        if contact.role:
            self.role_badge.set_type(contact.role)
            self.role_badge.show()
        else:
            self.role_badge.hide()

        # Name
        self.name_label.setText(contact.name)

        # Organization
        if contact.institution:
            self.org_label.setText(contact.institution.name)
        else:
            self.org_label.setText(contact.organization_name or "")

        # Location
        self.location_label.setText(contact.location or "—")

        # Email
        self.email_label.setText(contact.email or "—")
        self.email_btn.setEnabled(bool(contact.email))

        # Phone
        if contact.phone:
            self.phone_label.setText(contact.phone)
            self.phone_row_widget.show()
        else:
            self.phone_row_widget.hide()

        # Website
        if contact.website:
            display_url = contact.website.replace("https://", "").replace("http://", "")[:35]
            self.website_label.setText(f"{display_url}...")
            self.website_row_widget.show()
        else:
            self.website_row_widget.hide()

        # Relevance
        self.relevance_bar.set_value(int(contact.relevance_score * 100))

        # Social buttons
        self.linkedin_btn.setEnabled(bool(contact.linkedin))
        self.instagram_btn.setEnabled(bool(contact.instagram))
        self.twitter_btn.setEnabled(bool(contact.twitter))

        # Bio and notes
        self.bio_edit.setText(contact.bio or "")
        self.notes_edit.setText(contact.notes or "")


class ContactsView(QWidget):
    """View for browsing and managing contacts."""

    contact_selected = Signal(int)
    view_institution_requested = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._contacts: list[Contact] = []
        self._filtered: list[Contact] = []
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
        self.filter_panel = ContactFilterPanel()
        self.filter_panel.filters_changed.connect(self._apply_filters)
        self.filter_panel.setMinimumWidth(200)
        self.filter_panel.setMaximumWidth(320)
        splitter.addWidget(self.filter_panel)

        # Center panel: Table
        self.table = self._create_table()
        splitter.addWidget(self.table)

        # Right panel: Details
        self.detail_panel = ContactDetailPanel()
        self.detail_panel.open_website_requested.connect(self._open_website)
        self.detail_panel.send_email_requested.connect(self._send_email)
        self.detail_panel.log_interaction_requested.connect(self._log_interaction)
        self.detail_panel.open_linkedin_requested.connect(lambda: self._open_social("linkedin"))
        self.detail_panel.open_instagram_requested.connect(lambda: self._open_social("instagram"))
        self.detail_panel.open_twitter_requested.connect(lambda: self._open_social("twitter"))
        self.detail_panel.setMinimumWidth(280)
        self.detail_panel.setMaximumWidth(400)
        splitter.addWidget(self.detail_panel)

        # Set splitter sizes
        splitter.setSizes([240, 600, 320])

    def _create_table(self) -> QTableWidget:
        """Create the contacts table."""
        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels([
            "Name", "Role", "Organization", "Location", "Last Contact", "Status"
        ])

        # Configure header
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # Name
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # Role
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)  # Organization
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Location
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Last Contact
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)  # Status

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
            repo = ContactRepository(session)
            self._contacts = repo.get_all()

            # Update role filter dynamically
            roles = set(c.role for c in self._contacts if c.role)
            self.filter_panel.update_roles(list(roles))

        self._apply_filters()

    def _apply_filters(self) -> None:
        """Apply filters and update table."""
        filters = self.filter_panel.get_filters()

        filtered = []
        for contact in self._contacts:
            # Search filter
            if filters["search"]:
                searchable = f"{contact.name} {contact.organization_name or ''} {contact.bio or ''}".lower()
                if filters["search"] not in searchable:
                    continue

            # Role filter
            if filters["roles"] and contact.role not in filters["roles"]:
                continue

            # Status filter
            if filters["status"] and contact.status != filters["status"]:
                continue

            filtered.append(contact)

        self._filtered = filtered
        self.filter_panel.set_results_count(len(filtered), len(self._contacts))
        self._populate_table(filtered)

    def _populate_table(self, contacts: list[Contact]) -> None:
        """Populate the table with contacts."""
        self.table.setRowCount(len(contacts))

        for row, contact in enumerate(contacts):
            # Name (column 0)
            name_item = QTableWidgetItem(contact.name)
            name_item.setData(Qt.ItemDataRole.UserRole, contact.id)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, name_item)

            # Role (column 1)
            role_text = contact.role.replace("_", " ").title() if contact.role else ""
            role_item = QTableWidgetItem(role_text)
            role_item.setFlags(role_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, role_item)

            # Organization (column 2)
            org_text = contact.organization_name or ""
            org_item = QTableWidgetItem(org_text)
            org_item.setFlags(org_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, org_item)

            # Location (column 3)
            location_item = QTableWidgetItem(contact.location or "")
            location_item.setFlags(location_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, location_item)

            # Last Contact (column 4)
            last_contact_text = contact.last_contact.strftime("%b %d, %Y") if contact.last_contact else "—"
            last_contact_item = QTableWidgetItem(last_contact_text)
            last_contact_item.setFlags(last_contact_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, last_contact_item)

            # Status (column 5)
            status_text = contact.status.title() if contact.status else "New"
            status_item = QTableWidgetItem(status_text)
            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 5, status_item)

    def _on_selection_changed(self) -> None:
        """Handle table selection change."""
        selected = self.table.selectedItems()
        if not selected:
            return

        row = selected[0].row()
        id_item = self.table.item(row, 0)
        if id_item:
            contact_id = id_item.data(Qt.ItemDataRole.UserRole)
            self._selected_id = contact_id
            self._show_details(contact_id)
            self.contact_selected.emit(contact_id)

    def _show_details(self, contact_id: int) -> None:
        """Show details for selected contact."""
        with session_scope() as session:
            repo = ContactRepository(session)
            contact = repo.get_by_id(contact_id)

            if contact:
                self.detail_panel.show_contact(contact)

    def _open_website(self) -> None:
        """Open contact website."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = ContactRepository(session)
            contact = repo.get_by_id(self._selected_id)
            if contact and contact.website:
                webbrowser.open(contact.website)

    def _open_social(self, platform: str) -> None:
        """Open social media profile."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = ContactRepository(session)
            contact = repo.get_by_id(self._selected_id)
            if not contact:
                return

            url = None
            if platform == "linkedin" and contact.linkedin:
                url = contact.linkedin
            elif platform == "instagram" and contact.instagram:
                url = contact.instagram
            elif platform == "twitter" and contact.twitter:
                url = contact.twitter

            if url:
                webbrowser.open(url)

    def _send_email(self) -> None:
        """Open email client to send email."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = ContactRepository(session)
            contact = repo.get_by_id(self._selected_id)
            if contact and contact.email:
                webbrowser.open(f"mailto:{contact.email}")

    def _log_interaction(self) -> None:
        """Log an interaction with the contact."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = ContactRepository(session)
            contact = repo.get_by_id(self._selected_id)
            if not contact:
                return

            dialog = InteractionDialog(contact.name, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                notes = dialog.get_notes()
                if notes:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
                    new_note = f"[{timestamp}] {notes}"

                    if contact.notes:
                        contact.notes = f"{new_note}\n\n{contact.notes}"
                    else:
                        contact.notes = new_note

                    repo.record_contact(contact.id, contact.notes)
                    ToastManager.show_success("Interaction logged!")

        self.refresh()

    def _set_status(self, status: str) -> None:
        """Set the status of the selected contact."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = ContactRepository(session)
            contact = repo.get_by_id(self._selected_id)
            if contact:
                contact.status = status
                repo.update(contact)

        ToastManager.show_info(f"Status updated to {status}")
        self.refresh()

    def filter_by_institution(self, institution_id: int) -> None:
        """Filter to show contacts for a specific institution."""
        with session_scope() as session:
            repo = ContactRepository(session)
            self._contacts = repo.get_by_institution(institution_id)

        self._apply_filters()
