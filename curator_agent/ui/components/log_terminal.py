"""Log terminal widget for displaying real-time logs.

A styled terminal-like view that displays log messages with color coding.
"""

import logging
from typing import Optional

from PySide6.QtCore import QObject, Signal, Slot, Qt
from PySide6.QtGui import QFont, QTextCursor, QTextCharFormat, QColor
from PySide6.QtWidgets import (
    QPlainTextEdit,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QPushButton,
    QComboBox,
    QLabel,
    QCheckBox,
)

from curator_agent.ui.styles.colors import (
    BG_PRIMARY,
    BG_SECONDARY,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    BORDER_DEFAULT,
    SUCCESS,
    WARNING,
    ERROR,
    INFO,
    CRITICAL,
)
from curator_agent.ui.styles.spacing import SPACE_SM, SPACE_MD, RADIUS_MD


class QtLogHandler(logging.Handler, QObject):
    """Logging handler that emits Qt signals for each log record.

    This allows log messages to be safely passed to the UI thread.
    """

    log_record = Signal(str, str, str)  # level, logger_name, message

    def __init__(self, parent: Optional[QObject] = None) -> None:
        logging.Handler.__init__(self)
        QObject.__init__(self, parent)

        # Use a simple format for the terminal
        self.setFormatter(logging.Formatter("%(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        """Emit the log record as a Qt signal."""
        try:
            message = self.format(record)
            self.log_record.emit(record.levelname, record.name, message)
        except Exception:
            self.handleError(record)


class LogTerminalWidget(QWidget):
    """Terminal-style widget for displaying logs with color coding."""

    # Level colors
    LEVEL_COLORS = {
        "DEBUG": TEXT_SECONDARY,
        "INFO": SUCCESS,
        "WARNING": WARNING,
        "ERROR": ERROR,
        "CRITICAL": CRITICAL,
    }

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._log_handler: Optional[QtLogHandler] = None
        self._auto_scroll = True
        self._min_level = logging.DEBUG
        self._max_lines = 1000

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self) -> None:
        """Set up the terminal UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE_SM)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(SPACE_SM)

        # Level filter
        toolbar.addWidget(QLabel("Level:"))
        self._level_combo = QComboBox()
        self._level_combo.addItem("Debug", logging.DEBUG)
        self._level_combo.addItem("Info", logging.INFO)
        self._level_combo.addItem("Warning", logging.WARNING)
        self._level_combo.addItem("Error", logging.ERROR)
        self._level_combo.setCurrentIndex(0)
        self._level_combo.currentIndexChanged.connect(self._on_level_changed)
        toolbar.addWidget(self._level_combo)

        toolbar.addStretch()

        # Auto-scroll toggle
        self._auto_scroll_cb = QCheckBox("Auto-scroll")
        self._auto_scroll_cb.setChecked(True)
        self._auto_scroll_cb.toggled.connect(self._on_auto_scroll_toggled)
        toolbar.addWidget(self._auto_scroll_cb)

        # Clear button
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.clear)
        toolbar.addWidget(clear_btn)

        layout.addLayout(toolbar)

        # Terminal view
        self._terminal = QPlainTextEdit()
        self._terminal.setReadOnly(True)
        self._terminal.setMaximumBlockCount(self._max_lines)

        # Terminal styling
        font = QFont("SF Mono, Menlo, Monaco, Consolas, monospace", 11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self._terminal.setFont(font)

        self._terminal.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {BG_PRIMARY};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_DEFAULT};
                border-radius: {RADIUS_MD}px;
                padding: {SPACE_MD}px;
                selection-background-color: {INFO};
            }}
        """)

        layout.addWidget(self._terminal)

    def _connect_signals(self) -> None:
        """Connect internal signals."""
        pass

    def _on_level_changed(self, index: int) -> None:
        """Handle level filter change."""
        self._min_level = self._level_combo.currentData()

    def _on_auto_scroll_toggled(self, checked: bool) -> None:
        """Handle auto-scroll toggle."""
        self._auto_scroll = checked

    def attach_to_logger(self, logger_name: str = "curator_agent") -> QtLogHandler:
        """Attach to a logger and start receiving messages.

        Args:
            logger_name: Name of the logger to attach to

        Returns:
            The log handler (keep reference to prevent garbage collection)
        """
        self.detach_from_logger()

        self._log_handler = QtLogHandler(self)
        self._log_handler.setLevel(logging.DEBUG)
        self._log_handler.log_record.connect(self._on_log_record)

        logger = logging.getLogger(logger_name)
        logger.addHandler(self._log_handler)

        return self._log_handler

    def detach_from_logger(self) -> None:
        """Detach from the current logger."""
        if self._log_handler:
            # Remove from all loggers that might have it
            for logger_name in ["curator_agent", "curator_agent.research"]:
                logger = logging.getLogger(logger_name)
                if self._log_handler in logger.handlers:
                    logger.removeHandler(self._log_handler)

            self._log_handler.log_record.disconnect(self._on_log_record)
            self._log_handler = None

    @Slot(str, str, str)
    def _on_log_record(self, level: str, logger_name: str, message: str) -> None:
        """Handle incoming log record."""
        # Filter by level
        level_num = getattr(logging, level, logging.DEBUG)
        if level_num < self._min_level:
            return

        # Format the message with timestamp and level
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")

        # Get short logger name
        short_name = logger_name.replace("curator_agent.", "")
        if len(short_name) > 20:
            short_name = short_name[:17] + "..."

        # Append with color
        self._append_colored_line(timestamp, level, short_name, message)

    def _append_colored_line(
        self, timestamp: str, level: str, logger: str, message: str
    ) -> None:
        """Append a colored log line to the terminal."""
        cursor = self._terminal.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        # Timestamp format
        time_format = QTextCharFormat()
        time_format.setForeground(QColor(TEXT_SECONDARY))
        cursor.insertText(f"{timestamp} ", time_format)

        # Level format with color
        level_format = QTextCharFormat()
        level_color = self.LEVEL_COLORS.get(level, TEXT_PRIMARY)
        level_format.setForeground(QColor(level_color))
        level_format.setFontWeight(QFont.Weight.Bold)
        cursor.insertText(f"{level:8} ", level_format)

        # Logger name format
        logger_format = QTextCharFormat()
        logger_format.setForeground(QColor(TEXT_SECONDARY))
        cursor.insertText(f"[{logger:20}] ", logger_format)

        # Message format
        msg_format = QTextCharFormat()
        msg_format.setForeground(QColor(TEXT_PRIMARY))
        cursor.insertText(f"{message}\n", msg_format)

        # Auto-scroll to bottom
        if self._auto_scroll:
            self._terminal.setTextCursor(cursor)
            self._terminal.ensureCursorVisible()

    def append_info(self, message: str) -> None:
        """Append an info message."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._append_colored_line(timestamp, "INFO", "ui", message)

    def append_error(self, message: str) -> None:
        """Append an error message."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._append_colored_line(timestamp, "ERROR", "ui", message)

    def clear(self) -> None:
        """Clear the terminal."""
        self._terminal.clear()

    def get_handler(self) -> Optional[QtLogHandler]:
        """Get the current log handler."""
        return self._log_handler
