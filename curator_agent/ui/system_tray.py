"""System tray integration for Curator Agent."""

from typing import Callable, Optional

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QApplication

from curator_agent.config import get_config


class SystemTray:
    """System tray icon and menu."""

    def __init__(self, parent=None):
        self.config = get_config()
        self._callbacks: dict[str, Callable] = {}

        # Create tray icon
        self.tray = QSystemTrayIcon(parent)
        self.tray.setToolTip("Curator Agent")

        # Set icon (use app icon or default)
        app = QApplication.instance()
        if app and not app.windowIcon().isNull():
            self.tray.setIcon(app.windowIcon())
        else:
            # Use default icon
            self.tray.setIcon(QIcon.fromTheme("applications-other"))

        # Create menu
        self.menu = QMenu()
        self._setup_menu()
        self.tray.setContextMenu(self.menu)

        # Connect signals
        self.tray.activated.connect(self._on_activated)

    def _setup_menu(self) -> None:
        """Set up the context menu."""
        # Show/Hide
        self.show_action = QAction("Show Window", self.menu)
        self.show_action.triggered.connect(lambda: self._trigger_callback("show"))
        self.menu.addAction(self.show_action)

        self.menu.addSeparator()

        # Sync
        sync_action = QAction("Sync Now", self.menu)
        sync_action.triggered.connect(lambda: self._trigger_callback("sync"))
        self.menu.addAction(sync_action)

        # Research
        research_action = QAction("Run Research", self.menu)
        research_action.triggered.connect(lambda: self._trigger_callback("research"))
        self.menu.addAction(research_action)

        self.menu.addSeparator()

        # Status submenu
        status_menu = QMenu("Status", self.menu)

        self.deadlines_action = QAction("No critical deadlines", status_menu)
        self.deadlines_action.setEnabled(False)
        status_menu.addAction(self.deadlines_action)

        self.sync_status_action = QAction("Last sync: Never", status_menu)
        self.sync_status_action.setEnabled(False)
        status_menu.addAction(self.sync_status_action)

        self.menu.addMenu(status_menu)

        self.menu.addSeparator()

        # Quit
        quit_action = QAction("Quit", self.menu)
        quit_action.triggered.connect(lambda: self._trigger_callback("quit"))
        self.menu.addAction(quit_action)

    def show(self) -> None:
        """Show the tray icon."""
        if self.config.ui.show_system_tray:
            self.tray.show()

    def hide(self) -> None:
        """Hide the tray icon."""
        self.tray.hide()

    def set_callback(self, action: str, callback: Callable) -> None:
        """Set callback for a menu action.

        Args:
            action: Action name (show, sync, research, quit)
            callback: Callback function
        """
        self._callbacks[action] = callback

    def _trigger_callback(self, action: str) -> None:
        """Trigger a callback if set."""
        if action in self._callbacks:
            self._callbacks[action]()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            # Single click - show window
            self._trigger_callback("show")
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            # Double click - also show window
            self._trigger_callback("show")

    def update_deadline_status(self, critical_count: int) -> None:
        """Update the deadline status in menu."""
        if critical_count > 0:
            self.deadlines_action.setText(f"🔴 {critical_count} critical deadline(s)")
        else:
            self.deadlines_action.setText("✅ No critical deadlines")

    def update_sync_status(self, status: str) -> None:
        """Update the sync status in menu."""
        self.sync_status_action.setText(f"Last sync: {status}")

    def show_notification(
        self,
        title: str,
        message: str,
        icon: QSystemTrayIcon.MessageIcon = QSystemTrayIcon.MessageIcon.Information,
        duration: int = 5000,
    ) -> None:
        """Show a system notification.

        Args:
            title: Notification title
            message: Notification message
            icon: Icon type
            duration: Duration in milliseconds
        """
        self.tray.showMessage(title, message, icon, duration)
