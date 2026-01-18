"""View for managing partnerships (tech residencies, brand collaborations).

Design System Reference: tasks/prd-ui-redesign.md

Redesigned with:
- Pill toggle buttons for filters
- Modern styled detail panel with urgency badges
- Benefits displayed as styled list
- Toast notifications for actions
- Consistent spacing and colors
"""

import webbrowser
from datetime import datetime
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
from curator_agent.core.models import Partnership
from curator_agent.core.repositories.partnerships import PartnershipRepository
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


def get_partnership_urgency(partnership: Partnership) -> str:
    """Get urgency level based on partnership deadline."""
    if partnership.is_rolling:
        return "TRACKED"
    if not partnership.deadline:
        return "NONE"

    now = datetime.now()
    days_until = (partnership.deadline - now).days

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


class PartnershipFilterPanel(QFrame):
    """Filter panel for partnerships."""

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
        self.search_input.setPlaceholderText("Search partnerships...")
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
                ("tech_residency", "Tech Residency"),
                ("brand_collab", "Brand Collab"),
                ("research_lab", "Research Lab"),
                ("innovation_program", "Innovation"),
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
                ("researched", "Researched"),
                ("applied", "Applied"),
                ("active", "Active"),
                ("completed", "Completed"),
            ],
            exclusive=True,
        )
        self.status_pills.selection_changed.connect(self._on_filter_change)
        status_layout.addWidget(self.status_pills)
        layout.addWidget(status_group)

        # Options
        options_group = QGroupBox("OPTIONS")
        options_layout = QVBoxLayout(options_group)
        options_layout.setContentsMargins(0, 0, 0, 0)

        self.deadline_check = QCheckBox("Has Deadline")
        self.deadline_check.stateChanged.connect(self._on_filter_change)
        options_layout.addWidget(self.deadline_check)
        layout.addWidget(options_group)

        # Results count
        layout.addStretch()

        self.results_label = QLabel("Showing 0 partnerships")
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

        status = self.status_pills.get_selected()

        return {
            "search": self.search_input.text().lower(),
            "types": selected_types if isinstance(selected_types, list) else ([selected_types] if selected_types else None),
            "status": None if status == "all" else status,
            "deadline_only": self.deadline_check.isChecked(),
        }

    def set_results_count(self, showing: int, total: int, with_deadlines: int) -> None:
        """Update results count label."""
        if showing == total:
            self.results_label.setText(f"{total} partnerships ({with_deadlines} with applications)")
        else:
            self.results_label.setText(f"{showing} of {total} partnerships ({with_deadlines} with applications)")


class PartnershipDetailPanel(QFrame):
    """Detail panel for partnerships."""

    open_website_requested = Signal()
    open_application_requested = Signal()
    apply_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("detailPanel")
        self._current_partnership: Optional[Partnership] = None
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

        # Urgency badge
        self.urgency_badge = UrgencyBadge("NONE")
        layout.addWidget(self.urgency_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        # Type badge
        self.type_badge = TypeBadge("")
        layout.addWidget(self.type_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        # Name
        self.name_label = QLabel("Select a partnership")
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

        # Deadline row
        deadline_row = QHBoxLayout()
        deadline_icon = QLabel("📅")
        deadline_icon.setStyleSheet("background: transparent;")
        deadline_row.addWidget(deadline_icon)
        self.deadline_label = QLabel("")
        self.deadline_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent; font-weight: bold;")
        deadline_row.addWidget(self.deadline_label, 1)
        metadata_layout.addLayout(deadline_row)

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

        # Contact row
        self.contact_row_widget = QWidget()
        contact_row = QHBoxLayout(self.contact_row_widget)
        contact_row.setContentsMargins(0, 0, 0, 0)
        contact_icon = QLabel("👤")
        contact_icon.setStyleSheet("background: transparent;")
        contact_row.addWidget(contact_icon)
        self.contact_label = QLabel("")
        self.contact_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        contact_row.addWidget(self.contact_label, 1)
        metadata_layout.addWidget(self.contact_row_widget)

        # Relevance row
        relevance_row = QHBoxLayout()
        relevance_icon = QLabel("🎯")
        relevance_icon.setStyleSheet("background: transparent;")
        relevance_row.addWidget(relevance_icon)
        self.relevance_bar = RelevanceBar(value=0, show_label=True)
        relevance_row.addWidget(self.relevance_bar, 1)
        metadata_layout.addLayout(relevance_row)

        layout.addWidget(self.metadata_card)

        # Benefits section
        benefits_frame = QFrame()
        benefits_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        benefits_layout = QVBoxLayout(benefits_frame)
        benefits_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        benefits_layout.setSpacing(SPACE_SM)

        benefits_header = QLabel("Benefits")
        benefits_header.setFont(caption())
        benefits_header.setStyleSheet(f"color: {TEXT_TERTIARY}; background: transparent;")
        benefits_layout.addWidget(benefits_header)

        self.benefits_label = QLabel("")
        self.benefits_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        self.benefits_label.setWordWrap(True)
        benefits_layout.addWidget(self.benefits_label)

        layout.addWidget(benefits_frame)

        # Description
        self.description_edit = QTextEdit()
        self.description_edit.setReadOnly(True)
        self.description_edit.setMaximumHeight(80)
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

        # Requirements
        requirements_frame = QFrame()
        requirements_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border-radius: {RADIUS_MD}px;
            }}
        """)
        requirements_layout = QVBoxLayout(requirements_frame)
        requirements_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        requirements_layout.setSpacing(SPACE_SM)

        requirements_header = QLabel("Requirements")
        requirements_header.setFont(caption())
        requirements_header.setStyleSheet(f"color: {TEXT_TERTIARY}; background: transparent;")
        requirements_layout.addWidget(requirements_header)

        self.requirements_label = QLabel("")
        self.requirements_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        self.requirements_label.setWordWrap(True)
        requirements_layout.addWidget(self.requirements_label)

        layout.addWidget(requirements_frame)

        # Action buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(SPACE_SM)

        self.open_btn = IconButton("Open URL ↗", variant="secondary")
        self.open_btn.clicked.connect(self.open_website_requested.emit)
        button_layout.addWidget(self.open_btn)

        self.apply_btn = IconButton("Apply / Track", variant="primary")
        self.apply_btn.clicked.connect(self.apply_requested.emit)
        button_layout.addWidget(self.apply_btn)

        layout.addLayout(button_layout)

        # Stretch
        layout.addStretch()

    def _clear(self) -> None:
        """Clear all fields to default state."""
        self._current_partnership = None
        self.urgency_badge.hide()
        self.type_badge.hide()
        self.name_label.setText("Select a partnership")
        self.org_label.setText("")
        self.deadline_label.setText("—")
        self.website_label.setText("—")
        self.contact_label.setText("—")
        self.contact_row_widget.hide()
        self.relevance_bar.set_value(0)
        self.benefits_label.setText("")
        self.description_edit.setText("")
        self.requirements_label.setText("")
        self.apply_btn.setText("Apply / Track")
        self.apply_btn.setEnabled(True)

    def show_partnership(self, partnership: Partnership) -> None:
        """Display partnership details."""
        self._current_partnership = partnership

        # Urgency badge
        urgency = get_partnership_urgency(partnership)
        if urgency != "NONE":
            self.urgency_badge.set_urgency(urgency)
            self.urgency_badge.show()
        else:
            self.urgency_badge.hide()

        # Type badge
        if partnership.type:
            self.type_badge.set_type(partnership.type)
            self.type_badge.show()
        else:
            self.type_badge.hide()

        # Name and organization
        self.name_label.setText(partnership.name)
        self.org_label.setText(partnership.organization)

        # Deadline
        if partnership.is_rolling:
            self.deadline_label.setText("Rolling applications")
            self.deadline_label.setStyleSheet(f"color: {ACCENT_PRIMARY}; background: transparent; font-weight: bold;")
        elif partnership.deadline:
            now = datetime.now()
            diff = partnership.deadline - now
            deadline_text = partnership.deadline.strftime("%B %d, %Y")
            if diff.days < 0:
                deadline_text += " (Passed)"
            elif diff.days <= 7:
                deadline_text += f" ({diff.days}d left!)"
            elif diff.days <= 30:
                deadline_text += f" ({diff.days}d left)"
            self.deadline_label.setText(deadline_text)
            self.deadline_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent; font-weight: bold;")
        else:
            self.deadline_label.setText("No deadline")
            self.deadline_label.setStyleSheet(f"color: {TEXT_SECONDARY}; background: transparent;")

        # Website
        if partnership.website:
            display_url = partnership.website.replace("https://", "").replace("http://", "")[:35]
            self.website_label.setText(f"{display_url}...")
        else:
            self.website_label.setText("—")

        # Contact
        if partnership.contact_person or partnership.contact_email:
            contact_text = partnership.contact_person or ""
            if partnership.contact_email:
                contact_text += f" ({partnership.contact_email})" if contact_text else partnership.contact_email
            self.contact_label.setText(contact_text)
            self.contact_row_widget.show()
        else:
            self.contact_row_widget.hide()

        # Relevance
        self.relevance_bar.set_value(int(partnership.relevance_score * 100))

        # Benefits
        benefits = partnership.benefits_list
        if benefits:
            benefits_text = "\n".join([f"• {b}" for b in benefits])
            self.benefits_label.setText(benefits_text)
        else:
            self.benefits_label.setText("No benefits listed")

        # Description
        self.description_edit.setText(partnership.description or "No description available.")

        # Requirements
        self.requirements_label.setText(partnership.requirements or "No specific requirements")

        # Update apply button based on status
        if partnership.status == "applied":
            self.apply_btn.setText("Already Applied")
            self.apply_btn.setEnabled(False)
        elif partnership.status == "active":
            self.apply_btn.setText("Active Partnership")
            self.apply_btn.setEnabled(False)
        else:
            self.apply_btn.setText("Apply / Track")
            self.apply_btn.setEnabled(True)


class PartnershipsView(QWidget):
    """View for browsing and managing partnerships."""

    partnership_selected = Signal(int)
    apply_requested = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._partnerships: list[Partnership] = []
        self._filtered: list[Partnership] = []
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
        self.filter_panel = PartnershipFilterPanel()
        self.filter_panel.filters_changed.connect(self._apply_filters)
        self.filter_panel.setMinimumWidth(200)
        self.filter_panel.setMaximumWidth(320)
        splitter.addWidget(self.filter_panel)

        # Center panel: Table
        self.table = self._create_table()
        splitter.addWidget(self.table)

        # Right panel: Details
        self.detail_panel = PartnershipDetailPanel()
        self.detail_panel.open_website_requested.connect(self._open_website)
        self.detail_panel.open_application_requested.connect(self._open_application)
        self.detail_panel.apply_requested.connect(self._apply)
        self.detail_panel.setMinimumWidth(280)
        self.detail_panel.setMaximumWidth(400)
        splitter.addWidget(self.detail_panel)

        # Set splitter sizes
        splitter.setSizes([240, 600, 320])

    def _create_table(self) -> QTableWidget:
        """Create the partnerships table."""
        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels([
            "", "Name", "Organization", "Type", "Deadline", "Status"
        ])

        # Configure header
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # Urgency indicator
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Name
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)  # Organization
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Type
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Deadline
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)  # Status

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
            repo = PartnershipRepository(session)
            self._partnerships = repo.get_all()

        self._apply_filters()

    def _apply_filters(self) -> None:
        """Apply filters and update table."""
        filters = self.filter_panel.get_filters()

        filtered = []
        with_deadlines = 0

        for partnership in self._partnerships:
            # Search filter
            if filters["search"]:
                searchable = f"{partnership.name} {partnership.organization} {partnership.description or ''}".lower()
                if filters["search"] not in searchable:
                    continue

            # Type filter
            if filters["types"] and partnership.type not in filters["types"]:
                continue

            # Status filter
            if filters["status"] and partnership.status != filters["status"]:
                continue

            # Deadline filter
            if filters["deadline_only"] and not partnership.deadline and not partnership.is_rolling:
                continue

            filtered.append(partnership)
            if partnership.deadline or partnership.is_rolling:
                with_deadlines += 1

        self._filtered = filtered
        total_with_deadlines = sum(1 for p in self._partnerships if p.deadline or p.is_rolling)
        self.filter_panel.set_results_count(len(filtered), len(self._partnerships), total_with_deadlines)
        self._populate_table(filtered)

    def _populate_table(self, partnerships: list[Partnership]) -> None:
        """Populate the table with partnerships."""
        self.table.setRowCount(len(partnerships))

        for row, partnership in enumerate(partnerships):
            # Urgency indicator (column 0)
            urgency = get_partnership_urgency(partnership)
            urgency_item = QTableWidgetItem()
            urgency_color = get_urgency_color(urgency)
            urgency_item.setBackground(QColor(urgency_color))
            urgency_item.setFlags(urgency_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, urgency_item)

            # Name (column 1)
            name_item = QTableWidgetItem(partnership.name)
            name_item.setData(Qt.ItemDataRole.UserRole, partnership.id)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, name_item)

            # Organization (column 2)
            org_item = QTableWidgetItem(partnership.organization)
            org_item.setFlags(org_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, org_item)

            # Type (column 3)
            type_text = partnership.type.replace("_", " ").title() if partnership.type else ""
            type_item = QTableWidgetItem(type_text)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, type_item)

            # Deadline (column 4)
            if partnership.is_rolling:
                deadline_text = "Rolling"
            elif partnership.deadline:
                deadline_text = partnership.deadline.strftime("%b %d, %Y")
            else:
                deadline_text = "—"
            deadline_item = QTableWidgetItem(deadline_text)
            deadline_item.setFlags(deadline_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, deadline_item)

            # Status (column 5)
            status_text = partnership.status.title() if partnership.status else "New"
            status_item = QTableWidgetItem(status_text)
            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 5, status_item)

    def _on_selection_changed(self) -> None:
        """Handle table selection change."""
        selected = self.table.selectedItems()
        if not selected:
            return

        row = selected[0].row()
        id_item = self.table.item(row, 1)
        if id_item:
            partnership_id = id_item.data(Qt.ItemDataRole.UserRole)
            self._selected_id = partnership_id
            self._show_details(partnership_id)
            self.partnership_selected.emit(partnership_id)

    def _show_details(self, partnership_id: int) -> None:
        """Show details for selected partnership."""
        with session_scope() as session:
            repo = PartnershipRepository(session)
            partnership = repo.get_by_id(partnership_id)

            if partnership:
                self.detail_panel.show_partnership(partnership)

    def _open_website(self) -> None:
        """Open partnership website."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = PartnershipRepository(session)
            partnership = repo.get_by_id(self._selected_id)
            if partnership and partnership.website:
                webbrowser.open(partnership.website)

    def _open_application(self) -> None:
        """Open application URL."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = PartnershipRepository(session)
            partnership = repo.get_by_id(self._selected_id)
            if partnership and partnership.application_url:
                webbrowser.open(partnership.application_url)

    def _apply(self) -> None:
        """Start application process."""
        if self._selected_id:
            self.apply_requested.emit(self._selected_id)

            with session_scope() as session:
                repo = PartnershipRepository(session)
                partnership = repo.get_by_id(self._selected_id)
                if partnership and partnership.status == "new":
                    partnership.status = "researched"
                    repo.update(partnership)

            ToastManager.show_success("Partnership tracked!")
            self.refresh()

    def _set_status(self, status: str) -> None:
        """Set the status of the selected partnership."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = PartnershipRepository(session)
            partnership = repo.get_by_id(self._selected_id)
            if partnership:
                partnership.status = status
                repo.update(partnership)

        ToastManager.show_info(f"Status updated to {status}")
        self.refresh()
