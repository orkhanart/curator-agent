"""Toast notification component.

Design System Reference: tasks/prd-ui-redesign.md
"""

from typing import Optional, List
from enum import Enum

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, Property, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QApplication,
    QGraphicsOpacityEffect,
)

from curator_agent.ui.styles.colors import (
    BG_SECONDARY,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    BORDER_DEFAULT,
    SUCCESS,
    SUCCESS_BG,
    ERROR,
    ERROR_BG,
    WARNING,
    WARNING_BG,
    INFO,
    INFO_BG,
)
from curator_agent.ui.styles.spacing import RADIUS_MD, SPACE_SM, SPACE_MD


class ToastType(Enum):
    """Toast notification types."""
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Toast(QFrame):
    """A single toast notification.

    Features:
    - Colored left border based on type
    - Auto-dismiss with timer
    - Manual dismiss button
    - Fade in/out animation

    Example:
        toast = Toast("Operation completed!", ToastType.SUCCESS)
        toast.show()
    """

    dismissed = Signal()

    # Type configurations: (text_color, bg_color, border_color, icon)
    TYPE_CONFIG = {
        ToastType.SUCCESS: (SUCCESS, SUCCESS_BG, SUCCESS, "✓"),
        ToastType.ERROR: (ERROR, ERROR_BG, ERROR, "✕"),
        ToastType.WARNING: (WARNING, WARNING_BG, WARNING, "⚠"),
        ToastType.INFO: (INFO, INFO_BG, INFO, "ℹ"),
    }

    def __init__(
        self,
        message: str,
        toast_type: ToastType = ToastType.INFO,
        auto_dismiss: bool = True,
        duration: int = 3000,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._message = message
        self._type = toast_type
        self._auto_dismiss = auto_dismiss
        self._duration = duration

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._setup_ui()
        self._setup_animation()

        if self._auto_dismiss:
            QTimer.singleShot(self._duration, self.dismiss)

    def _setup_ui(self) -> None:
        """Set up the toast UI."""
        config = self.TYPE_CONFIG.get(self._type, self.TYPE_CONFIG[ToastType.INFO])
        text_color, bg_color, border_color, icon = config

        # Main container
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_SECONDARY};
                border: 1px solid {BORDER_DEFAULT};
                border-left: 4px solid {border_color};
                border-radius: {RADIUS_MD}px;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACE_MD, SPACE_SM, SPACE_SM, SPACE_SM)
        layout.setSpacing(SPACE_SM)

        # Icon
        icon_label = QLabel(icon)
        icon_label.setStyleSheet(f"""
            QLabel {{
                color: {text_color};
                font-size: 16px;
                background: transparent;
                border: none;
            }}
        """)
        layout.addWidget(icon_label)

        # Message
        msg_label = QLabel(self._message)
        msg_label.setStyleSheet(f"""
            QLabel {{
                color: {TEXT_PRIMARY};
                font-size: 13px;
                background: transparent;
                border: none;
            }}
        """)
        msg_label.setWordWrap(True)
        layout.addWidget(msg_label, 1)

        # Dismiss button (for error toasts or manual dismiss)
        if self._type == ToastType.ERROR or not self._auto_dismiss:
            dismiss_btn = QPushButton("✕")
            dismiss_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {TEXT_SECONDARY};
                    border: none;
                    padding: 4px;
                    font-size: 12px;
                }}
                QPushButton:hover {{
                    color: {TEXT_PRIMARY};
                }}
            """)
            dismiss_btn.clicked.connect(self.dismiss)
            layout.addWidget(dismiss_btn)

        self.setMinimumWidth(300)
        self.setMaximumWidth(400)
        self.adjustSize()

    def _setup_animation(self) -> None:
        """Set up fade animation."""
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(0)

        self._fade_in = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_in.setDuration(200)
        self._fade_in.setStartValue(0)
        self._fade_in.setEndValue(1)
        self._fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._fade_out = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_out.setDuration(200)
        self._fade_out.setStartValue(1)
        self._fade_out.setEndValue(0)
        self._fade_out.setEasingCurve(QEasingCurve.Type.InCubic)
        self._fade_out.finished.connect(self._on_fade_out_finished)

    def showEvent(self, event) -> None:
        """Start fade in animation when shown."""
        super().showEvent(event)
        self._fade_in.start()

    def dismiss(self) -> None:
        """Start dismiss animation."""
        self._fade_out.start()

    def _on_fade_out_finished(self) -> None:
        """Handle fade out completion."""
        self.dismissed.emit()
        self.close()
        self.deleteLater()


class ToastManager:
    """Singleton manager for toast notifications.

    Handles positioning and stacking of multiple toasts.

    Example:
        ToastManager.show_success("Item saved successfully!")
        ToastManager.show_error("Failed to save item")

        # Or use instance method:
        manager = ToastManager()
        manager.show_toast("Message", "success")
    """

    _instance: Optional["ToastManager"] = None
    _toasts: List[Toast] = []
    _parent: Optional[QWidget] = None

    MARGIN_BOTTOM = 20
    MARGIN_RIGHT = 20
    TOAST_SPACING = 10

    def __new__(cls, parent: Optional[QWidget] = None) -> "ToastManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._toasts = []
        if parent is not None:
            cls._parent = parent
        return cls._instance

    def show_toast(self, message: str, toast_type: str = "info") -> Toast:
        """Instance method to show a toast.

        Args:
            message: The message to display
            toast_type: One of 'success', 'error', 'warning', 'info'
        """
        type_map = {
            "success": ToastType.SUCCESS,
            "error": ToastType.ERROR,
            "warning": ToastType.WARNING,
            "info": ToastType.INFO,
        }
        return self._show_toast(message, type_map.get(toast_type, ToastType.INFO))

    @classmethod
    def get_instance(cls) -> "ToastManager":
        """Get the singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def _get_parent_window(cls) -> Optional[QWidget]:
        """Get the main application window."""
        app = QApplication.instance()
        if app:
            for widget in app.topLevelWidgets():
                if widget.isVisible() and hasattr(widget, 'isMainWindow'):
                    return widget
            # Fallback to first visible top-level widget
            for widget in app.topLevelWidgets():
                if widget.isVisible():
                    return widget
        return None

    @classmethod
    def _position_toast(cls, toast: Toast) -> None:
        """Position a toast in the bottom-right corner."""
        parent = cls._get_parent_window()
        if parent:
            screen_geom = parent.geometry()
        else:
            screen = QApplication.primaryScreen()
            screen_geom = screen.availableGeometry()

        # Calculate position
        x = screen_geom.right() - toast.width() - cls.MARGIN_RIGHT
        y = screen_geom.bottom() - cls.MARGIN_BOTTOM

        # Stack above existing toasts
        for existing in cls._toasts:
            if existing.isVisible():
                y -= existing.height() + cls.TOAST_SPACING

        y -= toast.height()

        toast.move(x, y)

    @classmethod
    def _show_toast(
        cls,
        message: str,
        toast_type: ToastType,
        auto_dismiss: bool = True,
        duration: int = 3000,
    ) -> Toast:
        """Show a toast notification."""
        toast = Toast(
            message=message,
            toast_type=toast_type,
            auto_dismiss=auto_dismiss,
            duration=duration,
        )

        # Add to tracking list
        cls._toasts.append(toast)
        toast.dismissed.connect(lambda: cls._remove_toast(toast))

        # Position and show
        cls._position_toast(toast)
        toast.show()

        return toast

    @classmethod
    def _remove_toast(cls, toast: Toast) -> None:
        """Remove a toast from tracking."""
        if toast in cls._toasts:
            cls._toasts.remove(toast)
            # Reposition remaining toasts
            cls._reposition_all()

    @classmethod
    def _reposition_all(cls) -> None:
        """Reposition all visible toasts."""
        parent = cls._get_parent_window()
        if parent:
            screen_geom = parent.geometry()
        else:
            screen = QApplication.primaryScreen()
            screen_geom = screen.availableGeometry()

        y = screen_geom.bottom() - cls.MARGIN_BOTTOM

        for toast in reversed(cls._toasts):
            if toast.isVisible():
                x = screen_geom.right() - toast.width() - cls.MARGIN_RIGHT
                y -= toast.height()
                toast.move(x, y)
                y -= cls.TOAST_SPACING

    @classmethod
    def show_success(cls, message: str, duration: int = 3000) -> Toast:
        """Show a success toast."""
        return cls._show_toast(message, ToastType.SUCCESS, duration=duration)

    @classmethod
    def show_error(cls, message: str, auto_dismiss: bool = False) -> Toast:
        """Show an error toast (manual dismiss by default)."""
        return cls._show_toast(message, ToastType.ERROR, auto_dismiss=auto_dismiss)

    @classmethod
    def show_warning(cls, message: str, duration: int = 5000) -> Toast:
        """Show a warning toast."""
        return cls._show_toast(message, ToastType.WARNING, duration=duration)

    @classmethod
    def show_info(cls, message: str, duration: int = 3000) -> Toast:
        """Show an info toast."""
        return cls._show_toast(message, ToastType.INFO, duration=duration)

    @classmethod
    def clear_all(cls) -> None:
        """Dismiss all toasts."""
        for toast in list(cls._toasts):
            toast.dismiss()
