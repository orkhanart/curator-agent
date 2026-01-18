"""Opportunities view with modern table and filters.

Design System Reference: tasks/prd-ui-redesign.md

Redesigned with:
- Urgency dot indicators instead of colored strips
- Two-line table rows (title + location)
- Pill toggle buttons for filters
- Styled detail panel with badges
- Toast notifications for actions
"""

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QSlider,
    QSplitter,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.models import Opportunity
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.ui.components import (
    ActionButton,
    IconButton,
    PillButtonGroup,
    PillToggleButton,
    RelevanceBar,
    ToastManager,
    TypeBadge,
    UrgencyBadge,
    UrgencyDot,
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
    SPACE_XL,
)
from curator_agent.ui.styles.typography import title_md, title_sm, body, body_sm, caption
from curator_agent.utils.date_parser import format_relative_date, get_deadline_urgency


class OpportunityTableDelegate(QStyledItemDelegate):
    """Custom delegate for rich table row rendering.

    Renders two-line cells with title and location.
    """

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        """Custom paint for table cells."""
        # Let default painting handle most cases
        super().paint(painter, option, index)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> None:
        """Return size hint for row height."""
        size = super().sizeHint(option, index)
        size.setHeight(HEIGHT_TABLE_ROW)
        return size


class FilterPanel(QFrame):
    """Modern filter panel with pill buttons and styled controls."""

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
        self.search_input.setPlaceholderText("Search opportunities...")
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
                ("residency", "Residency"),
                ("grant", "Grant"),
                ("festival", "Festival"),
                ("exhibition", "Exhibition"),
                ("award", "Award"),
                ("conference", "Conference"),
            ],
            exclusive=False,
        )
        # Select all by default
        for btn in self.type_pills._buttons.values():
            btn.setChecked(True)
        self.type_pills.selection_changed.connect(self._on_filter_change)
        type_layout.addWidget(self.type_pills)
        layout.addWidget(type_group)

        # Deadline filters
        deadline_group = QGroupBox("DEADLINE")
        deadline_layout = QVBoxLayout(deadline_group)
        deadline_layout.setContentsMargins(0, 0, 0, 0)

        self.deadline_pills = PillButtonGroup(
            options=[
                ("CRITICAL", "Critical"),
                ("URGENT", "Urgent"),
                ("UPCOMING", "Upcoming"),
                ("TRACKED", "Tracked"),
            ],
            exclusive=False,
        )
        # Select all by default
        for btn in self.deadline_pills._buttons.values():
            btn.setChecked(True)
        self.deadline_pills.selection_changed.connect(self._on_filter_change)
        deadline_layout.addWidget(self.deadline_pills)
        layout.addWidget(deadline_group)

        # Relevance slider
        relevance_group = QGroupBox("RELEVANCE")
        relevance_layout = QVBoxLayout(relevance_group)
        relevance_layout.setContentsMargins(0, 0, 0, 0)

        slider_row = QHBoxLayout()
        self.relevance_slider = QSlider(Qt.Orientation.Horizontal)
        self.relevance_slider.setRange(0, 100)
        self.relevance_slider.setValue(40)
        self.relevance_slider.valueChanged.connect(self._on_filter_change)
        slider_row.addWidget(self.relevance_slider)

        self.relevance_label = QLabel("Min: 40%")
        self.relevance_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        slider_row.addWidget(self.relevance_label)

        relevance_layout.addLayout(slider_row)
        layout.addWidget(relevance_group)

        # Status filters
        status_group = QGroupBox("STATUS")
        status_layout = QVBoxLayout(status_group)
        status_layout.setContentsMargins(0, 0, 0, 0)

        self.status_pills = PillButtonGroup(
            options=[
                ("all", "All"),
                ("new", "New"),
                ("tracked", "Tracked"),
                ("dismissed", "Dismissed"),
            ],
            exclusive=True,
        )
        self.status_pills.selection_changed.connect(self._on_filter_change)
        status_layout.addWidget(self.status_pills)
        layout.addWidget(status_group)

        # Results count
        layout.addStretch()

        self.results_label = QLabel("Showing 0 opportunities")
        self.results_label.setStyleSheet(f"""
            color: {TEXT_TERTIARY};
            font-size: 12px;
            padding: 8px 0;
            border-top: 1px solid {BORDER_DEFAULT};
        """)
        layout.addWidget(self.results_label)

    def _on_filter_change(self) -> None:
        """Handle any filter change."""
        # Update relevance label
        value = self.relevance_slider.value()
        self.relevance_label.setText(f"Min: {value}%")
        self.filters_changed.emit()

    def get_filters(self) -> dict:
        """Get current filter values."""
        selected_types = self.type_pills.get_selected()
        if not selected_types:
            selected_types = ["residency", "grant", "festival", "exhibition", "award", "conference"]

        selected_deadlines = self.deadline_pills.get_selected()
        if not selected_deadlines:
            selected_deadlines = ["CRITICAL", "URGENT", "UPCOMING", "TRACKED"]

        status = self.status_pills.get_selected()

        return {
            "search": self.search_input.text().lower(),
            "types": selected_types if isinstance(selected_types, list) else [selected_types],
            "deadlines": selected_deadlines if isinstance(selected_deadlines, list) else [selected_deadlines],
            "min_relevance": self.relevance_slider.value() / 100,
            "status": None if status == "all" else status,
        }

    def update_counts(self, type_counts: dict, deadline_counts: dict) -> None:
        """Update filter pill counts."""
        for type_key, count in type_counts.items():
            self.type_pills.set_count(type_key, count)
        for deadline_key, count in deadline_counts.items():
            self.deadline_pills.set_count(deadline_key, count)

    def set_results_count(self, showing: int, total: int) -> None:
        """Update results count label."""
        if showing == total:
            self.results_label.setText(f"Showing {total} opportunities")
        else:
            self.results_label.setText(f"Showing {showing} of {total} opportunities")


class DetailPanel(QFrame):
    """Modern detail panel with badges and styled content."""

    track_clicked = Signal()
    open_clicked = Signal()
    dismiss_clicked = Signal()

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

        # Urgency badge
        self.urgency_badge = UrgencyBadge("NONE")
        layout.addWidget(self.urgency_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        # Title
        self.title_label = QLabel("Select an opportunity")
        self.title_label.setFont(title_md())
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(self.title_label)

        # Organization (subtitle)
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

        # Deadline row
        deadline_row = QHBoxLayout()
        deadline_icon = QLabel("📅")
        deadline_icon.setStyleSheet("background: transparent;")
        deadline_row.addWidget(deadline_icon)
        self.deadline_label = QLabel("")
        self.deadline_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        deadline_row.addWidget(self.deadline_label, 1)
        metadata_layout.addLayout(deadline_row)

        # Relevance row
        relevance_row = QHBoxLayout()
        relevance_icon = QLabel("🎯")
        relevance_icon.setStyleSheet("background: transparent;")
        relevance_row.addWidget(relevance_icon)
        self.relevance_bar = RelevanceBar(value=0, show_label=True)
        relevance_row.addWidget(self.relevance_bar, 1)
        metadata_layout.addLayout(relevance_row)

        # Financials row (optional)
        self.financials_row_widget = QWidget()
        financials_row = QHBoxLayout(self.financials_row_widget)
        financials_row.setContentsMargins(0, 0, 0, 0)
        financials_icon = QLabel("💰")
        financials_icon.setStyleSheet("background: transparent;")
        financials_row.addWidget(financials_icon)
        self.financials_label = QLabel("")
        self.financials_label.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
        financials_row.addWidget(self.financials_label, 1)
        metadata_layout.addWidget(self.financials_row_widget)

        layout.addWidget(self.metadata_card)

        # Type badge
        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Type:"))
        self.type_badge = TypeBadge("")
        type_row.addWidget(self.type_badge)
        type_row.addStretch()
        layout.addLayout(type_row)

        # Description
        self.description_edit = QTextEdit()
        self.description_edit.setReadOnly(True)
        self.description_edit.setMaximumHeight(150)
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
        self.open_btn.clicked.connect(self.open_clicked.emit)
        button_layout.addWidget(self.open_btn)

        self.track_btn = IconButton("★ Track", variant="primary")
        self.track_btn.clicked.connect(self.track_clicked.emit)
        button_layout.addWidget(self.track_btn)

        self.dismiss_btn = IconButton("✕ Dismiss", variant="ghost")
        self.dismiss_btn.clicked.connect(self.dismiss_clicked.emit)
        button_layout.addWidget(self.dismiss_btn)

        layout.addLayout(button_layout)

        # Stretch
        layout.addStretch()

        # Footer metadata
        self.footer_label = QLabel("")
        self.footer_label.setFont(caption())
        self.footer_label.setStyleSheet(f"""
            color: {TEXT_TERTIARY};
            padding-top: 8px;
            border-top: 1px solid {BORDER_DEFAULT};
            background: transparent;
        """)
        layout.addWidget(self.footer_label)

    def _clear(self) -> None:
        """Clear all fields to default state."""
        self.urgency_badge.hide()
        self.title_label.setText("Select an opportunity")
        self.org_label.setText("")
        self.location_label.setText("—")
        self.deadline_label.setText("—")
        self.relevance_bar.set_value(0)
        self.financials_label.setText("—")
        self.type_badge.hide()
        self.description_edit.setText("")
        self.footer_label.setText("")

    def show_opportunity(self, opp: Opportunity) -> None:
        """Display opportunity details."""
        # Urgency
        if opp.deadline:
            urgency = get_deadline_urgency(opp.deadline)
            self.urgency_badge.set_urgency(urgency)
            self.urgency_badge.show()
        else:
            self.urgency_badge.hide()

        # Title and org
        self.title_label.setText(opp.title)
        self.org_label.setText(opp.org_name or "Unknown Organization")

        # Metadata
        self.location_label.setText(opp.org_location or "—")

        if opp.deadline:
            deadline_text = f"{opp.deadline.strftime('%B %d, %Y')} ({format_relative_date(opp.deadline)})"
        else:
            deadline_text = "Rolling" if opp.is_rolling else "No deadline"
        self.deadline_label.setText(deadline_text)

        self.relevance_bar.set_value(int(opp.relevance_score * 100))

        # Financials (if available)
        if hasattr(opp, 'financials') and opp.financials:
            self.financials_label.setText(opp.financials)
            self.financials_row_widget.show()
        else:
            self.financials_row_widget.hide()

        # Type
        if opp.type:
            self.type_badge.set_type(opp.type)
            self.type_badge.show()
        else:
            self.type_badge.hide()

        # Description
        self.description_edit.setText(opp.description or "No description available.")

        # Footer
        added_date = opp.created_at.strftime("%b %d, %Y") if opp.created_at else "Unknown"
        source = opp.source_url.split("/")[2] if opp.source_url else "Unknown"
        self.footer_label.setText(f"Added: {added_date} · Source: {source}")


class OpportunitiesView(QWidget):
    """View for browsing and filtering opportunities."""

    opportunity_selected = Signal(str)  # Emits opportunity ID
    opportunity_action = Signal(str, str)  # Emits (action, opportunity_id)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._opportunities: list[Opportunity] = []
        self._filtered: list[Opportunity] = []
        self._selected_id: Optional[str] = None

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
        self.filter_panel = FilterPanel()
        self.filter_panel.filters_changed.connect(self._apply_filters)
        self.filter_panel.setMinimumWidth(200)
        self.filter_panel.setMaximumWidth(320)
        splitter.addWidget(self.filter_panel)

        # Center panel: Table
        self.table = self._create_table()
        splitter.addWidget(self.table)

        # Right panel: Details
        self.detail_panel = DetailPanel()
        self.detail_panel.track_clicked.connect(self._on_track)
        self.detail_panel.open_clicked.connect(self._on_open)
        self.detail_panel.dismiss_clicked.connect(self._on_dismiss)
        self.detail_panel.setMinimumWidth(280)
        self.detail_panel.setMaximumWidth(400)
        splitter.addWidget(self.detail_panel)

        # Set splitter sizes
        splitter.setSizes([240, 600, 320])

    def _create_table(self) -> QTableWidget:
        """Create the opportunities table."""
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels([
            "", "Title", "Organization", "Deadline", "Type"
        ])

        # Configure header
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)  # Urgency dot
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Title
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)  # Organization
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Deadline
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Type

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
            repo = OpportunityRepository(session)
            self._opportunities = repo.get_all()

        self._apply_filters()

    def _apply_filters(self) -> None:
        """Apply filters and update table."""
        filters = self.filter_panel.get_filters()

        # Count by type and deadline for filter pills
        type_counts = {}
        deadline_counts = {}

        # Filter opportunities
        filtered = []
        for opp in self._opportunities:
            # Search filter
            if filters["search"]:
                searchable = f"{opp.title} {opp.org_name or ''} {opp.description or ''}".lower()
                if filters["search"] not in searchable:
                    continue

            # Type filter
            if opp.type not in filters["types"]:
                continue

            # Deadline urgency filter
            urgency = "NONE"
            if opp.deadline:
                urgency = get_deadline_urgency(opp.deadline)
                if urgency not in filters["deadlines"]:
                    continue

            # Relevance filter
            if opp.relevance_score < filters["min_relevance"]:
                continue

            # Status filter
            if filters["status"] and opp.status != filters["status"]:
                continue

            filtered.append(opp)

            # Count for pills
            if opp.type:
                type_counts[opp.type] = type_counts.get(opp.type, 0) + 1
            if urgency != "NONE":
                deadline_counts[urgency] = deadline_counts.get(urgency, 0) + 1

        self._filtered = filtered

        # Update counts
        self.filter_panel.update_counts(type_counts, deadline_counts)
        self.filter_panel.set_results_count(len(filtered), len(self._opportunities))

        # Update table
        self._populate_table(filtered)

    def _populate_table(self, opportunities: list[Opportunity]) -> None:
        """Populate the table with opportunities."""
        self.table.setRowCount(len(opportunities))

        for row, opp in enumerate(opportunities):
            # Urgency indicator (column 0) - empty cell, colored in stylesheet
            urgency = get_deadline_urgency(opp.deadline) if opp.deadline else "NONE"
            urgency_item = QTableWidgetItem()
            urgency_color = get_urgency_color(urgency)
            urgency_item.setBackground(QColor(urgency_color))
            urgency_item.setFlags(urgency_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, urgency_item)

            # Title with location subtitle (column 1)
            title_text = opp.title
            if opp.org_location:
                title_text = f"{opp.title}\n{opp.org_location}"
            title_item = QTableWidgetItem(title_text)
            title_item.setData(Qt.ItemDataRole.UserRole, opp.id)
            title_item.setFlags(title_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 1, title_item)

            # Organization (column 2)
            org_item = QTableWidgetItem(opp.org_name or "")
            org_item.setFlags(org_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, org_item)

            # Deadline (column 3)
            if opp.deadline:
                deadline_text = format_relative_date(opp.deadline)
            else:
                deadline_text = "Rolling" if opp.is_rolling else "—"
            deadline_item = QTableWidgetItem(deadline_text)
            deadline_item.setFlags(deadline_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 3, deadline_item)

            # Type (column 4)
            type_item = QTableWidgetItem(opp.type.capitalize() if opp.type else "")
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, type_item)

    def _on_selection_changed(self) -> None:
        """Handle table selection change."""
        selected = self.table.selectedItems()
        if not selected:
            return

        # Get opportunity ID from title column
        row = selected[0].row()
        id_item = self.table.item(row, 1)
        if id_item:
            opp_id = id_item.data(Qt.ItemDataRole.UserRole)
            self._selected_id = opp_id
            self._show_details(opp_id)
            self.opportunity_selected.emit(opp_id)

    def _show_details(self, opp_id: str) -> None:
        """Show details for selected opportunity."""
        with session_scope() as session:
            repo = OpportunityRepository(session)
            opp = repo.get_by_id(opp_id)

            if opp:
                self.detail_panel.show_opportunity(opp)

    def _on_open(self) -> None:
        """Open opportunity URL in browser."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = OpportunityRepository(session)
            opp = repo.get_by_id(self._selected_id)

            if opp and opp.source_url:
                import webbrowser
                webbrowser.open(opp.source_url)

    def _on_track(self) -> None:
        """Track the selected opportunity."""
        if self._selected_id:
            self.opportunity_action.emit("track", self._selected_id)
            self._update_status("tracked")
            ToastManager.show_success("Opportunity tracked successfully!")

    def _on_dismiss(self) -> None:
        """Dismiss the selected opportunity."""
        if self._selected_id:
            self.opportunity_action.emit("dismiss", self._selected_id)
            self._update_status("dismissed")
            ToastManager.show_info("Opportunity dismissed")

    def _update_status(self, new_status: str) -> None:
        """Update opportunity status."""
        if not self._selected_id:
            return

        with session_scope() as session:
            repo = OpportunityRepository(session)
            opp = repo.get_by_id(self._selected_id)
            if opp:
                opp.status = new_status

        self.refresh()

    def select_opportunity(self, opp_id: str) -> None:
        """Select an opportunity by ID in the table."""
        for row in range(self.table.rowCount()):
            id_item = self.table.item(row, 1)  # Title column has ID
            if id_item and id_item.data(Qt.ItemDataRole.UserRole) == opp_id:
                self.table.selectRow(row)
                self.table.scrollToItem(id_item)
                self._show_details(opp_id)
                break
