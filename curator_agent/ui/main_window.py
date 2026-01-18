"""Main application window."""

from typing import Any, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from curator_agent.config import get_config
from curator_agent.core.database import init_db, session_scope
from curator_agent.scheduler.manager import get_scheduler, start_scheduler, stop_scheduler
from curator_agent.ui.dialogs.export_dialog import ExportDialog
from curator_agent.ui.dialogs.import_dialog import ImportDialog
from curator_agent.ui.dialogs.settings_dialog import SettingsDialog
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
from curator_agent.ui.styles.spacing import RADIUS_MD, RADIUS_SM, SPACE_LG, SPACE_MD, SPACE_SM
from curator_agent.ui.views.applications_view import ApplicationsView
from curator_agent.ui.views.contacts_view import ContactsView
from curator_agent.ui.views.dashboard_view import DashboardView
from curator_agent.ui.views.events_view import EventsView
from curator_agent.ui.views.institutions_view import InstitutionsView
from curator_agent.ui.views.opportunities_view import OpportunitiesView
from curator_agent.ui.views.partnerships_view import PartnershipsView
from curator_agent.ui.views.sources_view import SourcesView
from curator_agent.ui.widgets.research_panel import ResearchPanel
from curator_agent.ui.icons import Icons
from curator_agent.ui.components.toast import ToastManager


class MainWindow(QMainWindow):
    """Main application window with tabs."""

    # Signals
    sync_requested = Signal()
    research_requested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self.config = get_config()

        # Initialize database
        init_db()

        self._setup_window()
        self._setup_menu_bar()
        self._setup_toolbar()
        self._setup_tabs()
        self._setup_status_bar()

        # Start scheduler
        self._scheduler = get_scheduler()
        self._scheduler.start()

        # Connect to scheduler signals for real completion events
        self._scheduler.signals.sync_completed.connect(self._on_sync_complete)
        self._scheduler.signals.verification_completed.connect(self._on_verification_complete)
        self._scheduler.signals.job_failed.connect(self._on_job_failed)

        # Status update timer
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._update_status)
        self._status_timer.start(60000)  # Update every minute

        # Initial status update
        self._update_status()

    def _setup_window(self) -> None:
        """Configure window properties."""
        self.setWindowTitle("Curator Agent")
        self.resize(
            self.config.ui.window_width,
            self.config.ui.window_height,
        )

        # Apply dark theme to main window
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {BG_PRIMARY};
            }}
            QMenuBar {{
                background-color: {BG_SECONDARY};
                color: {TEXT_PRIMARY};
                border-bottom: 1px solid {BORDER_SUBTLE};
                padding: {SPACE_SM}px;
            }}
            QMenuBar::item {{
                background-color: transparent;
                padding: {SPACE_SM}px {SPACE_MD}px;
                border-radius: {RADIUS_SM}px;
            }}
            QMenuBar::item:selected {{
                background-color: {BG_TERTIARY};
            }}
            QMenu {{
                background-color: {BG_SECONDARY};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_SM}px 0;
            }}
            QMenu::item {{
                padding: {SPACE_SM}px {SPACE_LG}px;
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

        # Center on screen
        screen = self.screen().geometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)

    def _setup_menu_bar(self) -> None:
        """Create menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("&File")

        import_action = QAction("&Import Data...", self)
        import_action.triggered.connect(self._on_import)
        file_menu.addAction(import_action)

        export_action = QAction("&Export Data...", self)
        export_action.triggered.connect(self._on_export)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        settings_action = QAction("&Settings...", self)
        settings_action.setShortcut(QKeySequence("Ctrl+,"))
        settings_action.triggered.connect(self._on_settings)
        file_menu.addAction(settings_action)

        file_menu.addSeparator()

        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # Research menu
        research_menu = menubar.addMenu("&Research")

        run_all_action = QAction("Run &All Categories", self)
        run_all_action.triggered.connect(lambda: self._on_research("all"))
        research_menu.addAction(run_all_action)

        research_menu.addSeparator()

        # Add category-specific actions
        categories = ["residencies", "grants", "festivals", "exhibitions", "awards"]
        for cat in categories:
            action = QAction(f"Research {cat.capitalize()}", self)
            action.triggered.connect(lambda checked, c=cat: self._on_research(c))
            research_menu.addAction(action)

        # Sync menu
        sync_menu = menubar.addMenu("&Sync")

        sync_now_action = QAction("Sync &Now", self)
        sync_now_action.setShortcut(QKeySequence("Ctrl+S"))
        sync_now_action.triggered.connect(self._on_sync)
        sync_menu.addAction(sync_now_action)

        verify_action = QAction("&Verify URLs", self)
        verify_action.triggered.connect(self._on_verify)
        sync_menu.addAction(verify_action)

        # Help menu
        help_menu = menubar.addMenu("&Help")

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _setup_toolbar(self) -> None:
        """Create toolbar buttons (will be added to tab bar area)."""
        # Toolbar buttons are now created in _setup_tabs
        pass

    def _get_toolbar_button_style(self, accent: bool = False) -> str:
        """Get stylesheet for toolbar buttons."""
        if accent:
            return f"""
                QPushButton {{
                    background-color: {ACCENT_PRIMARY};
                    color: white;
                    border: none;
                    border-radius: {RADIUS_SM}px;
                    padding: {SPACE_SM}px {SPACE_MD}px;
                    font-size: 12px;
                    font-weight: 500;
                    min-width: 80px;
                }}
                QPushButton:hover {{
                    background-color: #3b82f6;
                }}
                QPushButton:pressed {{
                    background-color: #1d4ed8;
                }}
            """
        return f"""
            QPushButton {{
                background-color: {BG_TERTIARY};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: {SPACE_SM}px {SPACE_MD}px;
                font-size: 12px;
                font-weight: 500;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: {BG_PRIMARY};
                border-color: {BORDER_DEFAULT};
            }}
            QPushButton:pressed {{
                background-color: {BORDER_SUBTLE};
            }}
        """

    def _setup_tabs(self) -> None:
        """Create main tab widget with toolbar buttons in corner."""
        # Create central widget with header and tabs
        central_widget = QWidget()
        central_layout = QVBoxLayout(central_widget)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        # Header bar with tabs on left and buttons on right
        header_widget = QWidget()
        header_widget.setStyleSheet(f"background-color: {BG_SECONDARY};")
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, SPACE_MD, 0)
        header_layout.setSpacing(0)

        # Tab widget
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                border: none;
                background-color: {BG_PRIMARY};
            }}
            QTabWidget::tab-bar {{
                alignment: left;
            }}
            QTabBar {{
                background-color: {BG_SECONDARY};
            }}
            QTabBar::tab {{
                background-color: {BG_SECONDARY};
                color: {TEXT_MUTED};
                border: none;
                border-bottom: 2px solid transparent;
                padding: {SPACE_MD}px {SPACE_LG}px;
                margin: 0;
                font-size: 12px;
                font-weight: 500;
                min-width: 80px;
            }}
            QTabBar::tab:selected {{
                color: {TEXT_PRIMARY};
                border-bottom: 2px solid {ACCENT_PRIMARY};
            }}
            QTabBar::tab:hover:!selected {{
                color: {TEXT_SECONDARY};
                background-color: {BG_TERTIARY};
            }}
        """)

        # Prevent tab text truncation
        self.tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self.tabs.setUsesScrollButtons(True)

        # Create corner widget with action buttons
        corner_widget = QWidget()
        corner_widget.setStyleSheet("background-color: transparent;")
        corner_layout = QHBoxLayout(corner_widget)
        corner_layout.setContentsMargins(0, 0, 0, 0)
        corner_layout.setSpacing(SPACE_SM)

        # Common button style for icon buttons
        icon_btn_style = f"""
            QPushButton {{
                background-color: {BG_TERTIARY};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: 6px;
                min-width: 36px;
                min-height: 36px;
            }}
            QPushButton:hover {{
                background-color: {BG_PRIMARY};
                border-color: {BORDER_DEFAULT};
            }}
            QPushButton:pressed {{
                background-color: {BORDER_SUBTLE};
            }}
        """

        # Common button style for text buttons
        text_btn_style = f"""
            QPushButton {{
                background-color: {BG_TERTIARY};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: {RADIUS_SM}px;
                padding: 6px 12px;
                font-size: 13px;
                font-weight: 500;
                min-height: 36px;
            }}
            QPushButton:hover {{
                background-color: {BG_PRIMARY};
                border-color: {BORDER_DEFAULT};
            }}
            QPushButton:pressed {{
                background-color: {BORDER_SUBTLE};
            }}
        """

        # Refresh button (reload data from database)
        self.refresh_btn = QPushButton()
        self.refresh_btn.setIcon(Icons.get("refresh", size=20))
        self.refresh_btn.setToolTip("Refresh all data")
        self.refresh_btn.setStyleSheet(icon_btn_style)
        self.refresh_btn.clicked.connect(self.refresh_all_views)
        corner_layout.addWidget(self.refresh_btn)

        # Sync button
        self.sync_btn = QPushButton(" Sync")
        self.sync_btn.setIcon(Icons.get("cloud", size=18))
        self.sync_btn.setToolTip("Sync to Notion")
        self.sync_btn.setStyleSheet(text_btn_style)
        self.sync_btn.clicked.connect(self._on_sync)
        corner_layout.addWidget(self.sync_btn)

        # Settings button
        self.settings_btn = QPushButton()
        self.settings_btn.setIcon(Icons.get("settings", size=20))
        self.settings_btn.setToolTip("Settings")
        self.settings_btn.setStyleSheet(icon_btn_style)
        self.settings_btn.clicked.connect(self._on_settings)
        corner_layout.addWidget(self.settings_btn)

        # Set corner widget on the right side of tabs
        self.tabs.setCornerWidget(corner_widget, Qt.Corner.TopRightCorner)

        central_layout.addWidget(self.tabs)
        self.setCentralWidget(central_widget)

        # Dashboard tab (first)
        self.dashboard_view = DashboardView()
        self.dashboard_view.navigate_to_opportunities.connect(lambda: self.tabs.setCurrentWidget(self.opportunities_view))
        self.dashboard_view.navigate_to_applications.connect(lambda: self.tabs.setCurrentWidget(self.applications_view))
        self.dashboard_view.navigate_to_events.connect(lambda: self.tabs.setCurrentWidget(self.events_view))
        self.dashboard_view.opportunity_selected.connect(self._on_dashboard_opportunity_selected)
        self.tabs.addTab(self.dashboard_view, "📊 Dashboard")

        # Opportunities tab
        self.opportunities_view = OpportunitiesView()
        self.tabs.addTab(self.opportunities_view, "🎯 Opportunities")

        # Institutions tab
        self.institutions_view = InstitutionsView()
        self.institutions_view.view_events_requested.connect(self._on_view_institution_events)
        self.institutions_view.view_contacts_requested.connect(self._on_view_institution_contacts)
        self.tabs.addTab(self.institutions_view, "🏛️ Institutions")

        # Events tab
        self.events_view = EventsView()
        self.tabs.addTab(self.events_view, "📅 Events")

        # Contacts tab
        self.contacts_view = ContactsView()
        self.tabs.addTab(self.contacts_view, "👤 Contacts")

        # Partnerships tab
        self.partnerships_view = PartnershipsView()
        self.tabs.addTab(self.partnerships_view, "🤝 Partnerships")

        # Applications tab
        self.applications_view = ApplicationsView()
        self.tabs.addTab(self.applications_view, "📋 Applications")

        # Sources tab
        self.sources_view = SourcesView()
        self.tabs.addTab(self.sources_view, "📚 Sources")

        # Research tab
        self.research_panel = ResearchPanel()
        self.tabs.addTab(self.research_panel, "🔬 Research")

    def _setup_status_bar(self) -> None:
        """Create status bar."""
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet(f"""
            QStatusBar {{
                background-color: {BG_SECONDARY};
                color: {TEXT_MUTED};
                border-top: 1px solid {BORDER_SUBTLE};
                padding: {SPACE_SM}px {SPACE_MD}px;
                font-size: 11px;
            }}
            QStatusBar::item {{
                border: none;
            }}
            QLabel {{
                color: {TEXT_MUTED};
            }}
        """)
        self.setStatusBar(self.status_bar)

        # Sync status indicator
        self.sync_indicator = QLabel("●")
        self.sync_indicator.setStyleSheet(f"color: {ACCENT_SUCCESS}; font-size: 10px;")
        self.status_bar.addWidget(self.sync_indicator)

        # Sync status label
        self.sync_status_label = QLabel("Ready")
        self.status_bar.addWidget(self.sync_status_label)

        # Separator
        separator = QLabel("│")
        separator.setStyleSheet(f"color: {BORDER_SUBTLE};")
        self.status_bar.addWidget(separator)

        # Next job label
        self.next_job_label = QLabel("Next: --")
        self.status_bar.addWidget(self.next_job_label)

        # Permanent widgets (right side)
        self.count_label = QLabel("0 opportunities")
        self.count_label.setStyleSheet(f"""
            background-color: {BG_TERTIARY};
            color: {TEXT_SECONDARY};
            padding: 2px {SPACE_SM}px;
            border-radius: {RADIUS_SM}px;
            font-weight: 500;
        """)
        self.status_bar.addPermanentWidget(self.count_label)

    def _update_status(self) -> None:
        """Update status bar information."""
        # Update opportunity count
        with session_scope() as session:
            from curator_agent.core.repositories.opportunities import OpportunityRepository
            repo = OpportunityRepository(session)
            count = repo.count()
            self.count_label.setText(f"📊 {count} opportunities")

        # Update next job
        jobs = self._scheduler.get_jobs()
        if jobs:
            # Find next scheduled job
            next_job = min(
                (j for j in jobs if j.get("next_run")),
                key=lambda j: j.get("next_run", ""),
                default=None,
            )
            if next_job:
                self.next_job_label.setText(f"Next: {next_job['name']}")

    def _on_import(self) -> None:
        """Handle import action."""
        dialog = ImportDialog(self)
        dialog.import_complete.connect(self._on_import_complete)
        dialog.exec()

    def _on_import_complete(self, imported: int, failed: int) -> None:
        """Handle import completion."""
        self.status_bar.showMessage(f"Imported {imported} items ({failed} skipped/failed)", 5000)
        self._on_refresh()

    def _on_export(self) -> None:
        """Handle export action."""
        dialog = ExportDialog(self)
        dialog.export_complete.connect(self._on_export_complete)
        dialog.exec()

    def _on_export_complete(self, file_path: str) -> None:
        """Handle export completion."""
        self.status_bar.showMessage(f"Exported to {file_path}", 5000)

    def _on_settings(self) -> None:
        """Handle settings action."""
        dialog = SettingsDialog(self)
        dialog.settings_changed.connect(self._on_settings_changed)
        dialog.exec()

    def _on_settings_changed(self) -> None:
        """Handle settings change."""
        self.status_bar.showMessage("Settings saved. Some changes may require restart.", 5000)

    def refresh_all_views(self) -> None:
        """Refresh data in all views from database."""
        self.status_bar.showMessage("Refreshing data...", 0)

        # Refresh each view
        views = [
            self.dashboard_view,
            self.opportunities_view,
            self.institutions_view,
            self.events_view,
            self.contacts_view,
            self.partnerships_view,
            self.applications_view,
            self.sources_view,
        ]

        for view in views:
            if hasattr(view, "refresh"):
                view.refresh()

        self.status_bar.showMessage("Data refreshed", 3000)

    def _on_sync(self) -> None:
        """Handle sync action."""
        self.sync_indicator.setStyleSheet(f"color: #f59e0b; font-size: 10px;")
        self.sync_status_label.setText("Syncing...")
        self.status_bar.showMessage("Syncing with Notion...", 0)

        # Run sync in scheduler - completion handled by signal
        self._scheduler.run_job_now("notion_sync")

    def _on_sync_complete(self, success: bool, message: str) -> None:
        """Handle sync completion signal from scheduler."""
        if success:
            self.sync_indicator.setStyleSheet(f"color: {ACCENT_SUCCESS}; font-size: 10px;")
            self.sync_status_label.setText("Ready")
            self.status_bar.showMessage("Sync completed successfully", 5000)
            ToastManager.show_success("Notion sync completed")
        else:
            self.sync_indicator.setStyleSheet("color: #ef4444; font-size: 10px;")
            self.sync_status_label.setText("Sync failed")
            self.status_bar.showMessage(f"Sync failed: {message}", 5000)
            ToastManager.show_error(f"Sync failed: {message}")
        self._update_status()
        self._on_refresh()

    def _on_verify(self) -> None:
        """Handle URL verification action."""
        self.status_bar.showMessage("Verifying URLs...", 0)
        # Run verification in scheduler - completion handled by signal
        self._scheduler.run_job_now("url_verification")

    def _on_verification_complete(self, verified: int, failed: int) -> None:
        """Handle verification completion signal from scheduler."""
        self.status_bar.showMessage(f"Verification complete: {verified} OK, {failed} failed", 5000)
        if failed > 0:
            ToastManager.show_warning(f"URL verification: {failed} URLs failed")
        else:
            ToastManager.show_success(f"All {verified} URLs verified successfully")
        self._on_refresh()

    def _on_job_failed(self, job_id: str, error: str) -> None:
        """Handle job failure signal from scheduler."""
        self.status_bar.showMessage(f"Background job '{job_id}' failed: {error}", 5000)
        # Show error toast for user visibility
        job_names = {
            "notion_sync": "Notion sync",
            "url_verification": "URL verification",
            "deadline_alerts": "Deadline alerts",
            "weekly_research": "Weekly research",
        }
        job_name = job_names.get(job_id, job_id)
        ToastManager.show_error(f"{job_name} failed: {error}")

    def _on_research(self, category: str) -> None:
        """Handle research action."""
        self.status_bar.showMessage(f"Starting research: {category}...", 0)
        self.research_requested.emit(category)

        # Switch to research tab
        self.tabs.setCurrentWidget(self.research_panel)

        # Start research in panel
        if category == "all":
            self.research_panel.start_all()
        else:
            self.research_panel.start_category(category)

    def _on_refresh(self) -> None:
        """Handle refresh action."""
        self.dashboard_view.refresh()
        self.opportunities_view.refresh()
        self.institutions_view.refresh()
        self.events_view.refresh()
        self.contacts_view.refresh()
        self.partnerships_view.refresh()
        self.applications_view.refresh()
        self.sources_view.refresh()
        self._update_status()
        self.status_bar.showMessage("Refreshed", 2000)

    def _on_dashboard_opportunity_selected(self, opp_id: str) -> None:
        """Handle opportunity selection from dashboard."""
        self.tabs.setCurrentWidget(self.opportunities_view)
        self.opportunities_view.select_opportunity(opp_id)

    def _on_view_institution_events(self, institution_id: int) -> None:
        """Switch to events view filtered by institution."""
        self.events_view.filter_by_institution(institution_id)
        self.tabs.setCurrentWidget(self.events_view)

    def _on_view_institution_contacts(self, institution_id: int) -> None:
        """Switch to contacts view filtered by institution."""
        self.contacts_view.filter_by_institution(institution_id)
        self.tabs.setCurrentWidget(self.contacts_view)

    def _on_about(self) -> None:
        """Show about dialog."""
        QMessageBox.about(
            self,
            "About Curator Agent",
            "Curator Agent v1.0\n\n"
            "Desktop application for tracking art opportunities.\n\n"
            "Focus: New media art, AI art, generative art\n\n"
            "Built with PySide6, SQLAlchemy, and Claude API",
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        """Handle window close."""
        # Stop scheduler
        stop_scheduler()

        # Accept close
        event.accept()
