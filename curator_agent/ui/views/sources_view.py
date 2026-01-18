"""Sources view for managing verified sources and directories."""

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.models import Directory, Source
from curator_agent.core.repositories.sources import DirectoryRepository, SourceRepository
from curator_agent.ui.components import IconButton, ToastManager, TypeBadge
from curator_agent.ui.dialogs.source_dialog import AddDirectoryDialog, AddSourceDialog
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
)
from curator_agent.ui.styles.spacing import (
    HEIGHT_TABLE_ROW,
    RADIUS_MD,
    RADIUS_SM,
    SPACE_LG,
    SPACE_MD,
    SPACE_SM,
)


class SourceDetailPanel(QFrame):
    """Panel showing selected source details."""

    view_url_requested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up detail panel UI."""
        self.setFixedWidth(320)
        self.setStyleSheet(f"""
            SourceDetailPanel {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_MD}px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        layout.setSpacing(SPACE_MD)

        # Header
        header_layout = QHBoxLayout()
        self.type_badge = TypeBadge("Source")
        header_layout.addWidget(self.type_badge)
        header_layout.addStretch()

        self.verified_badge = QLabel("Verified")
        self.verified_badge.setStyleSheet(f"""
            background-color: {ACCENT_SUCCESS}22;
            color: {ACCENT_SUCCESS};
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 500;
        """)
        header_layout.addWidget(self.verified_badge)

        layout.addLayout(header_layout)

        # Name
        self.name_label = QLabel("Select a source")
        self.name_label.setStyleSheet(f"""
            font-size: 16px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
        """)
        self.name_label.setWordWrap(True)
        layout.addWidget(self.name_label)

        # URL
        self.url_label = QLabel()
        self.url_label.setStyleSheet(f"color: {ACCENT_PRIMARY}; font-size: 12px;")
        self.url_label.setWordWrap(True)
        self.url_label.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.url_label)

        # Metadata card
        self.metadata_card = QFrame()
        self.metadata_card.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_MD}px;
            }}
        """)
        metadata_layout = QVBoxLayout(self.metadata_card)
        metadata_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        metadata_layout.setSpacing(SPACE_SM)

        self.category_row = self._create_metadata_row("Category", "—")
        metadata_layout.addWidget(self.category_row)

        self.region_row = self._create_metadata_row("Region", "—")
        metadata_layout.addWidget(self.region_row)

        self.focus_row = self._create_metadata_row("Focus", "—")
        metadata_layout.addWidget(self.focus_row)

        layout.addWidget(self.metadata_card)

        # Notes section
        self.notes_section = QFrame()
        self.notes_section.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_MD}px;
            }}
        """)
        notes_layout = QVBoxLayout(self.notes_section)
        notes_layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        notes_layout.setSpacing(SPACE_SM)

        notes_header = QLabel("Notes")
        notes_header.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-weight: 500;")
        notes_layout.addWidget(notes_header)

        self.notes_label = QLabel("—")
        self.notes_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        self.notes_label.setWordWrap(True)
        notes_layout.addWidget(self.notes_label)

        layout.addWidget(self.notes_section)

        # Action buttons
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(SPACE_SM)

        self.open_btn = IconButton(icon_char="🔗", tooltip="Open URL", size=36)
        self.open_btn.clicked.connect(self._on_open_url)
        actions_layout.addWidget(self.open_btn)

        actions_layout.addStretch()
        layout.addLayout(actions_layout)

        layout.addStretch()
        self._current_url = ""

    def _create_metadata_row(self, label: str, value: str) -> QWidget:
        """Create a metadata row widget."""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)

        label_widget = QLabel(label)
        label_widget.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        label_widget.setFixedWidth(80)
        layout.addWidget(label_widget)

        value_widget = QLabel(value)
        value_widget.setObjectName("value")
        value_widget.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px;")
        value_widget.setWordWrap(True)
        layout.addWidget(value_widget, 1)

        return widget

    def _update_metadata_row(self, row: QWidget, value: str) -> None:
        """Update the value of a metadata row."""
        value_label = row.findChild(QLabel, "value")
        if value_label:
            value_label.setText(value or "—")

    def update_source(self, source: Optional[Source]) -> None:
        """Update panel with source data."""
        if not source:
            self.name_label.setText("Select a source")
            self.url_label.setText("")
            self._update_metadata_row(self.category_row, "—")
            self._update_metadata_row(self.region_row, "—")
            self._update_metadata_row(self.focus_row, "—")
            self.notes_label.setText("—")
            self.verified_badge.setVisible(False)
            self._current_url = ""
            return

        self.name_label.setText(source.name)
        self.url_label.setText(source.url or "")
        self._current_url = source.url or ""

        self._update_metadata_row(self.category_row, source.category or "—")

        regions = source.region_list if hasattr(source, 'region_list') else []
        region_text = ", ".join(regions[:3]) if regions else "—"
        if len(regions) > 3:
            region_text += f" +{len(regions) - 3}"
        self._update_metadata_row(self.region_row, region_text)

        self._update_metadata_row(self.focus_row, source.focus if hasattr(source, 'focus') and source.focus else "—")
        self.notes_label.setText(source.notes if hasattr(source, 'notes') and source.notes else "—")

        self.verified_badge.setVisible(source.verified)

    def update_directory(self, directory: Optional[Directory]) -> None:
        """Update panel with directory data."""
        if not directory:
            self.name_label.setText("Select a directory")
            self.url_label.setText("")
            self._update_metadata_row(self.category_row, "—")
            self._update_metadata_row(self.region_row, "—")
            self._update_metadata_row(self.focus_row, "—")
            self.notes_label.setText("—")
            self.verified_badge.setVisible(False)
            self._current_url = ""
            return

        self.type_badge = TypeBadge("Directory")
        self.name_label.setText(directory.name)
        self.url_label.setText(directory.url or "")
        self._current_url = directory.url or ""

        self._update_metadata_row(self.category_row, directory.type or "—")
        self._update_metadata_row(self.region_row, "—")
        self._update_metadata_row(self.focus_row, "—")
        self.notes_label.setText(directory.notes if hasattr(directory, 'notes') and directory.notes else "—")

        self.verified_badge.setVisible(directory.verified)

    def _on_open_url(self) -> None:
        """Handle open URL button."""
        if self._current_url:
            self.view_url_requested.emit(self._current_url)


class SourcesView(QWidget):
    """View for managing sources and directories."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._sources: list[Source] = []
        self._directories: list[Directory] = []
        self._toast_manager = ToastManager(self)

        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        """Set up the UI layout."""
        self.setStyleSheet(f"background-color: {BG_PRIMARY};")

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(SPACE_LG, SPACE_LG, SPACE_LG, SPACE_LG)
        main_layout.setSpacing(SPACE_LG)

        # Left content area
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(SPACE_MD)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(SPACE_MD)

        title_section = QVBoxLayout()
        title_section.setSpacing(2)

        title = QLabel("Sources & Directories")
        title.setStyleSheet(f"""
            font-size: 20px;
            font-weight: 600;
            color: {TEXT_PRIMARY};
        """)
        title_section.addWidget(title)

        self.subtitle = QLabel("Manage verified sources and aggregator directories")
        self.subtitle.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        title_section.addWidget(self.subtitle)

        header_layout.addLayout(title_section)
        header_layout.addStretch()

        self.refresh_btn = IconButton(icon_char="⟳", tooltip="Refresh", size=32)
        self.refresh_btn.clicked.connect(self.refresh)
        header_layout.addWidget(self.refresh_btn)

        content_layout.addLayout(header_layout)

        # Tabs with modern styling
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_MD}px;
                background-color: {BG_SECONDARY};
                padding: {SPACE_MD}px;
            }}
            QTabBar::tab {{
                background-color: {BG_TERTIARY};
                color: {TEXT_SECONDARY};
                border: 1px solid {BORDER_SUBTLE};
                padding: {SPACE_SM}px {SPACE_LG}px;
                margin-right: 2px;
                border-top-left-radius: {RADIUS_SM}px;
                border-top-right-radius: {RADIUS_SM}px;
                min-width: 120px;
            }}
            QTabBar::tab:selected {{
                background-color: {BG_SECONDARY};
                color: {TEXT_PRIMARY};
                border-bottom-color: {BG_SECONDARY};
            }}
            QTabBar::tab:hover:!selected {{
                background-color: {BG_SECONDARY};
            }}
        """)
        content_layout.addWidget(self.tabs)

        # Sources tab
        sources_widget = self._create_sources_tab()
        self.tabs.addTab(sources_widget, f"✓ Verified Sources")

        # Directories tab
        directories_widget = self._create_directories_tab()
        self.tabs.addTab(directories_widget, f"📂 Directories")

        main_layout.addWidget(content_widget, 1)

        # Detail panel
        self.detail_panel = SourceDetailPanel()
        self.detail_panel.view_url_requested.connect(self._on_open_url)
        main_layout.addWidget(self.detail_panel)

    def _create_sources_tab(self) -> QWidget:
        """Create the sources tab."""
        widget = QWidget()
        widget.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_MD)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(SPACE_MD)

        self.source_search = QLineEdit()
        self.source_search.setPlaceholderText("🔍  Search sources...")
        self.source_search.setStyleSheet(f"""
            QLineEdit {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_SM}px {SPACE_MD}px;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {ACCENT_PRIMARY};
            }}
            QLineEdit::placeholder {{
                color: {TEXT_MUTED};
            }}
        """)
        self.source_search.textChanged.connect(self._filter_sources)
        toolbar.addWidget(self.source_search, 1)

        add_btn = IconButton(icon_char="+", tooltip="Add Source", size=32)
        add_btn.setStyleSheet(f"""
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
        add_btn.clicked.connect(self._on_add_source)
        toolbar.addWidget(add_btn)

        layout.addLayout(toolbar)

        # Table
        self.sources_table = QTableWidget()
        self.sources_table.setColumnCount(5)
        self.sources_table.setHorizontalHeaderLabels([
            "Name", "URL", "Category", "Region", "Verified"
        ])
        self._style_table(self.sources_table)
        self.sources_table.itemSelectionChanged.connect(self._on_source_selected)

        header = self.sources_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        layout.addWidget(self.sources_table)

        # Stats
        self.sources_stats = QLabel()
        self.sources_stats.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(self.sources_stats)

        return widget

    def _create_directories_tab(self) -> QWidget:
        """Create the directories tab."""
        widget = QWidget()
        widget.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_MD)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(SPACE_MD)

        self.dir_search = QLineEdit()
        self.dir_search.setPlaceholderText("🔍  Search directories...")
        self.dir_search.setStyleSheet(f"""
            QLineEdit {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_SM}px {SPACE_MD}px;
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {ACCENT_PRIMARY};
            }}
            QLineEdit::placeholder {{
                color: {TEXT_MUTED};
            }}
        """)
        self.dir_search.textChanged.connect(self._filter_directories)
        toolbar.addWidget(self.dir_search, 1)

        add_btn = IconButton(icon_char="+", tooltip="Add Directory", size=32)
        add_btn.setStyleSheet(f"""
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
        add_btn.clicked.connect(self._on_add_directory)
        toolbar.addWidget(add_btn)

        layout.addLayout(toolbar)

        # Table
        self.directories_table = QTableWidget()
        self.directories_table.setColumnCount(4)
        self.directories_table.setHorizontalHeaderLabels([
            "Name", "URL", "Type", "Verified"
        ])
        self._style_table(self.directories_table)
        self.directories_table.itemSelectionChanged.connect(self._on_directory_selected)

        header = self.directories_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        layout.addWidget(self.directories_table)

        # Stats
        self.directories_stats = QLabel()
        self.directories_stats.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        layout.addWidget(self.directories_stats)

        return widget

    def _style_table(self, table: QTableWidget) -> None:
        """Apply modern dark styling to a table."""
        table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {BG_TERTIARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_MD}px;
                gridline-color: {BORDER_SUBTLE};
                color: {TEXT_PRIMARY};
                font-size: 13px;
            }}
            QTableWidget::item {{
                padding: {SPACE_SM}px;
                border-bottom: 1px solid {BORDER_SUBTLE};
            }}
            QTableWidget::item:selected {{
                background-color: {ACCENT_PRIMARY}22;
                color: {TEXT_PRIMARY};
            }}
            QTableWidget::item:hover {{
                background-color: {BG_SECONDARY};
            }}
            QHeaderView::section {{
                background-color: {BG_SECONDARY};
                color: {TEXT_MUTED};
                font-weight: 500;
                font-size: 11px;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                padding: {SPACE_SM}px {SPACE_MD}px;
                border: none;
                border-bottom: 1px solid {BORDER_SUBTLE};
            }}
            QScrollBar:vertical {{
                background-color: {BG_TERTIARY};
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
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setAlternatingRowColors(False)

    def refresh(self) -> None:
        """Refresh data from database."""
        self._load_sources()
        self._load_directories()

    def _load_sources(self) -> None:
        """Load sources into table."""
        with session_scope() as session:
            repo = SourceRepository(session)
            self._sources = repo.get_all()

            self.sources_table.setRowCount(len(self._sources))

            for row, source in enumerate(self._sources):
                self.sources_table.setRowHeight(row, HEIGHT_TABLE_ROW)

                name_item = QTableWidgetItem(source.name)
                name_item.setData(Qt.ItemDataRole.UserRole, source.id)
                self.sources_table.setItem(row, 0, name_item)

                url_item = QTableWidgetItem(source.url or "")
                url_item.setForeground(Qt.GlobalColor.cyan)
                self.sources_table.setItem(row, 1, url_item)

                self.sources_table.setItem(row, 2, QTableWidgetItem(source.category or ""))

                regions = source.region_list if hasattr(source, 'region_list') else []
                region_text = ", ".join(regions[:2])
                if len(regions) > 2:
                    region_text += f" +{len(regions) - 2}"
                self.sources_table.setItem(row, 3, QTableWidgetItem(region_text))

                verified_item = QTableWidgetItem("✓" if source.verified else "—")
                verified_item.setForeground(
                    Qt.GlobalColor.green if source.verified else Qt.GlobalColor.gray
                )
                verified_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.sources_table.setItem(row, 4, verified_item)

            # Update stats
            verified_count = sum(1 for s in self._sources if s.verified)
            self.sources_stats.setText(
                f"{len(self._sources)} sources ({verified_count} verified)"
            )

    def _load_directories(self) -> None:
        """Load directories into table."""
        with session_scope() as session:
            repo = DirectoryRepository(session)
            self._directories = repo.get_all()

            self.directories_table.setRowCount(len(self._directories))

            for row, directory in enumerate(self._directories):
                self.directories_table.setRowHeight(row, HEIGHT_TABLE_ROW)

                name_item = QTableWidgetItem(directory.name)
                name_item.setData(Qt.ItemDataRole.UserRole, directory.id)
                self.directories_table.setItem(row, 0, name_item)

                url_item = QTableWidgetItem(directory.url or "")
                url_item.setForeground(Qt.GlobalColor.cyan)
                self.directories_table.setItem(row, 1, url_item)

                self.directories_table.setItem(row, 2, QTableWidgetItem(directory.type or ""))

                verified_item = QTableWidgetItem("✓" if directory.verified else "—")
                verified_item.setForeground(
                    Qt.GlobalColor.green if directory.verified else Qt.GlobalColor.gray
                )
                verified_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.directories_table.setItem(row, 3, verified_item)

            # Update stats
            verified_count = sum(1 for d in self._directories if d.verified)
            self.directories_stats.setText(
                f"{len(self._directories)} directories ({verified_count} verified)"
            )

    def _on_source_selected(self) -> None:
        """Handle source selection."""
        selected = self.sources_table.selectedItems()
        if not selected:
            self.detail_panel.update_source(None)
            return

        row = selected[0].row()
        source_id = self.sources_table.item(row, 0).data(Qt.ItemDataRole.UserRole)

        with session_scope() as session:
            repo = SourceRepository(session)
            source = repo.get_by_id(source_id)
            self.detail_panel.update_source(source)

    def _on_directory_selected(self) -> None:
        """Handle directory selection."""
        selected = self.directories_table.selectedItems()
        if not selected:
            self.detail_panel.update_directory(None)
            return

        row = selected[0].row()
        directory_id = self.directories_table.item(row, 0).data(Qt.ItemDataRole.UserRole)

        with session_scope() as session:
            repo = DirectoryRepository(session)
            directory = repo.get_by_id(directory_id)
            self.detail_panel.update_directory(directory)

    def _filter_sources(self, text: str) -> None:
        """Filter sources table by search text."""
        text = text.lower()
        for row in range(self.sources_table.rowCount()):
            match = False
            for col in range(self.sources_table.columnCount()):
                item = self.sources_table.item(row, col)
                if item and text in item.text().lower():
                    match = True
                    break
            self.sources_table.setRowHidden(row, not match)

    def _filter_directories(self, text: str) -> None:
        """Filter directories table by search text."""
        text = text.lower()
        for row in range(self.directories_table.rowCount()):
            match = False
            for col in range(self.directories_table.columnCount()):
                item = self.directories_table.item(row, col)
                if item and text in item.text().lower():
                    match = True
                    break
            self.directories_table.setRowHidden(row, not match)

    def _on_add_source(self) -> None:
        """Handle add source button."""
        dialog = AddSourceDialog(self)
        dialog.source_added.connect(self._on_source_added)
        dialog.exec()

    def _on_source_added(self, source_id: int) -> None:
        """Handle source added."""
        self._toast_manager.show_toast("Source added", "success")
        self._load_sources()

    def _on_add_directory(self) -> None:
        """Handle add directory button."""
        dialog = AddDirectoryDialog(self)
        dialog.directory_added.connect(self._on_directory_added)
        dialog.exec()

    def _on_directory_added(self, directory_id: int) -> None:
        """Handle directory added."""
        self._toast_manager.show_toast("Directory added", "success")
        self._load_directories()

    def _on_open_url(self, url: str) -> None:
        """Open URL in browser."""
        import webbrowser
        webbrowser.open(url)
        self._toast_manager.show_toast("Opening in browser...", "info")
