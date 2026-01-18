"""Settings dialog for application configuration."""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QSyntaxHighlighter, QTextCharFormat, QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from curator_agent.config import APP_DIR, get_config, reload_config
from curator_agent.core.logging_config import get_logger

logger = get_logger("ui.dialogs.settings_dialog")


class YamlHighlighter(QSyntaxHighlighter):
    """Simple syntax highlighter for YAML files."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._formats = {}

        # Keys (words followed by colon)
        key_format = QTextCharFormat()
        key_format.setForeground(QColor("#7dd3fc"))  # Light blue
        key_format.setFontWeight(QFont.Weight.Bold)
        self._formats["key"] = key_format

        # Strings
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#86efac"))  # Light green
        self._formats["string"] = string_format

        # Comments
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#6b7280"))  # Gray
        comment_format.setFontItalic(True)
        self._formats["comment"] = comment_format

        # List markers
        list_format = QTextCharFormat()
        list_format.setForeground(QColor("#fbbf24"))  # Amber
        self._formats["list"] = list_format

    def highlightBlock(self, text: str) -> None:
        import re

        # Comments
        if text.strip().startswith("#"):
            self.setFormat(0, len(text), self._formats["comment"])
            return

        # Keys (word: at start of significant content)
        key_match = re.match(r"^(\s*)([a-zA-Z_][a-zA-Z0-9_]*)(:)", text)
        if key_match:
            start = key_match.start(2)
            length = len(key_match.group(2)) + 1
            self.setFormat(start, length, self._formats["key"])

        # List markers
        list_match = re.match(r"^(\s*)(-)(\s)", text)
        if list_match:
            self.setFormat(list_match.start(2), 1, self._formats["list"])

        # Quoted strings
        for match in re.finditer(r'"([^"]*)"', text):
            self.setFormat(match.start(), match.end() - match.start(), self._formats["string"])


class MarkdownHighlighter(QSyntaxHighlighter):
    """Simple syntax highlighter for Markdown files."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._formats = {}

        # Headers
        header_format = QTextCharFormat()
        header_format.setForeground(QColor("#c084fc"))  # Purple
        header_format.setFontWeight(QFont.Weight.Bold)
        self._formats["header"] = header_format

        # Bold
        bold_format = QTextCharFormat()
        bold_format.setFontWeight(QFont.Weight.Bold)
        self._formats["bold"] = bold_format

        # Code
        code_format = QTextCharFormat()
        code_format.setForeground(QColor("#86efac"))  # Green
        code_format.setFontFamily("monospace")
        self._formats["code"] = code_format

        # YAML frontmatter
        frontmatter_format = QTextCharFormat()
        frontmatter_format.setForeground(QColor("#7dd3fc"))  # Light blue
        self._formats["frontmatter"] = frontmatter_format

    def highlightBlock(self, text: str) -> None:
        import re

        # YAML frontmatter delimiter
        if text.strip() == "---":
            self.setFormat(0, len(text), self._formats["frontmatter"])
            return

        # Headers
        if text.startswith("#"):
            self.setFormat(0, len(text), self._formats["header"])
            return

        # Bold text
        for match in re.finditer(r"\*\*([^*]+)\*\*", text):
            self.setFormat(match.start(), match.end() - match.start(), self._formats["bold"])

        # Inline code
        for match in re.finditer(r"`([^`]+)`", text):
            self.setFormat(match.start(), match.end() - match.start(), self._formats["code"])


class SettingsDialog(QDialog):
    """Application settings dialog with tabs."""

    settings_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(800, 600)
        self._config = get_config()
        self._query_blocks_modified = False
        self._agent_command_modified = False
        self._current_agent_file = None
        self._setup_ui()
        self._load_settings()

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # Tab widget
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # General tab
        self.tabs.addTab(self._create_general_tab(), "General")

        # Research tab
        self.tabs.addTab(self._create_research_tab(), "Research")

        # Notion tab
        self.tabs.addTab(self._create_notion_tab(), "Notion")

        # Claude tab
        self.tabs.addTab(self._create_claude_tab(), "Claude AI")

        # Scheduler tab
        self.tabs.addTab(self._create_scheduler_tab(), "Scheduler")

        # Data Management tab
        self.tabs.addTab(self._create_data_tab(), "Data Management")

        # Query Blocks tab
        self.tabs.addTab(self._create_query_blocks_tab(), "Query Blocks")

        # Agent Commands tab
        self.tabs.addTab(self._create_agent_commands_tab(), "Agent Commands")

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.reset_btn = QPushButton("Reset to Defaults")
        self.reset_btn.clicked.connect(self._reset_to_defaults)
        btn_layout.addWidget(self.reset_btn)

        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self._save_settings)
        self.save_btn.setDefault(True)
        btn_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _create_general_tab(self) -> QWidget:
        """Create the general settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Data directory
        data_group = QGroupBox("Data Location")
        data_layout = QFormLayout(data_group)

        data_dir_layout = QHBoxLayout()
        self.data_dir = QLineEdit()
        self.data_dir.setReadOnly(True)
        data_dir_layout.addWidget(self.data_dir)

        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_data_dir)
        data_dir_layout.addWidget(browse_btn)

        data_layout.addRow("Data Directory:", data_dir_layout)

        open_btn = QPushButton("Open in Finder")
        open_btn.clicked.connect(self._open_data_dir)
        data_layout.addRow("", open_btn)

        layout.addWidget(data_group)

        # UI Settings
        ui_group = QGroupBox("User Interface")
        ui_layout = QFormLayout(ui_group)

        self.window_width = QSpinBox()
        self.window_width.setRange(800, 3840)
        self.window_width.setSuffix(" px")
        ui_layout.addRow("Default Width:", self.window_width)

        self.window_height = QSpinBox()
        self.window_height.setRange(600, 2160)
        self.window_height.setSuffix(" px")
        ui_layout.addRow("Default Height:", self.window_height)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("System Default", "system")
        self.theme_combo.addItem("Light", "light")
        self.theme_combo.addItem("Dark", "dark")
        ui_layout.addRow("Theme:", self.theme_combo)

        self.show_tray = QCheckBox("Show in system tray")
        ui_layout.addRow("", self.show_tray)

        self.start_minimized = QCheckBox("Start minimized")
        ui_layout.addRow("", self.start_minimized)

        layout.addWidget(ui_group)

        layout.addStretch()
        return widget

    def _create_research_tab(self) -> QWidget:
        """Create the research settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Request settings
        request_group = QGroupBox("Request Settings")
        request_layout = QFormLayout(request_group)

        self.concurrent_requests = QSpinBox()
        self.concurrent_requests.setRange(1, 20)
        self.concurrent_requests.setToolTip("Maximum number of simultaneous requests")
        request_layout.addRow("Concurrent Requests:", self.concurrent_requests)

        self.requests_per_minute = QSpinBox()
        self.requests_per_minute.setRange(1, 120)
        self.requests_per_minute.setToolTip("Rate limit for requests")
        request_layout.addRow("Requests per Minute:", self.requests_per_minute)

        self.request_timeout = QSpinBox()
        self.request_timeout.setRange(5, 120)
        self.request_timeout.setSuffix(" seconds")
        request_layout.addRow("Request Timeout:", self.request_timeout)

        layout.addWidget(request_group)

        # Relevance thresholds
        relevance_group = QGroupBox("Relevance Scoring")
        relevance_layout = QFormLayout(relevance_group)

        self.high_relevance_min = QSpinBox()
        self.high_relevance_min.setRange(50, 100)
        self.high_relevance_min.setSuffix("%")
        self.high_relevance_min.setToolTip("Minimum score for HIGH relevance")
        relevance_layout.addRow("High Relevance:", self.high_relevance_min)

        self.medium_relevance_min = QSpinBox()
        self.medium_relevance_min.setRange(20, 80)
        self.medium_relevance_min.setSuffix("%")
        self.medium_relevance_min.setToolTip("Minimum score for MEDIUM relevance")
        relevance_layout.addRow("Medium Relevance:", self.medium_relevance_min)

        layout.addWidget(relevance_group)

        layout.addStretch()
        return widget

    def _create_notion_tab(self) -> QWidget:
        """Create the Notion settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # API Key
        api_group = QGroupBox("Notion API")
        api_layout = QFormLayout(api_group)

        self.notion_api_key = QLineEdit()
        self.notion_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.notion_api_key.setPlaceholderText("secret_...")
        api_layout.addRow("API Key:", self.notion_api_key)

        key_btns = QHBoxLayout()
        self.show_notion_key = QPushButton("Show")
        self.show_notion_key.setCheckable(True)
        self.show_notion_key.toggled.connect(self._toggle_notion_key_visibility)
        key_btns.addWidget(self.show_notion_key)

        self.test_notion_btn = QPushButton("Test Connection")
        self.test_notion_btn.clicked.connect(self._test_notion_connection)
        key_btns.addWidget(self.test_notion_btn)
        key_btns.addStretch()

        api_layout.addRow("", key_btns)

        layout.addWidget(api_group)

        # Database IDs (read-only display)
        db_group = QGroupBox("Connected Databases")
        db_layout = QFormLayout(db_group)

        self.opportunities_db = QLineEdit()
        self.opportunities_db.setReadOnly(True)
        db_layout.addRow("Opportunities:", self.opportunities_db)

        self.sources_db = QLineEdit()
        self.sources_db.setReadOnly(True)
        db_layout.addRow("Sources:", self.sources_db)

        layout.addWidget(db_group)

        layout.addStretch()
        return widget

    def _create_claude_tab(self) -> QWidget:
        """Create the Claude AI settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # API Key
        api_group = QGroupBox("Claude API")
        api_layout = QFormLayout(api_group)

        self.claude_api_key = QLineEdit()
        self.claude_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.claude_api_key.setPlaceholderText("sk-ant-...")
        api_layout.addRow("API Key:", self.claude_api_key)

        key_btns = QHBoxLayout()
        self.show_claude_key = QPushButton("Show")
        self.show_claude_key.setCheckable(True)
        self.show_claude_key.toggled.connect(self._toggle_claude_key_visibility)
        key_btns.addWidget(self.show_claude_key)

        self.test_claude_btn = QPushButton("Test Connection")
        self.test_claude_btn.clicked.connect(self._test_claude_connection)
        key_btns.addWidget(self.test_claude_btn)
        key_btns.addStretch()

        api_layout.addRow("", key_btns)

        layout.addWidget(api_group)

        # Model settings
        model_group = QGroupBox("Model Settings")
        model_layout = QFormLayout(model_group)

        self.claude_model = QComboBox()
        self.claude_model.addItem("Claude Sonnet 4", "claude-sonnet-4-20250514")
        self.claude_model.addItem("Claude Opus 4.5", "claude-opus-4-5-20251101")
        self.claude_model.addItem("Claude Haiku 3.5", "claude-3-5-haiku-20241022")
        model_layout.addRow("Model:", self.claude_model)

        self.max_tokens = QSpinBox()
        self.max_tokens.setRange(256, 8192)
        self.max_tokens.setSingleStep(256)
        model_layout.addRow("Max Tokens:", self.max_tokens)

        layout.addWidget(model_group)

        layout.addStretch()
        return widget

    def _create_scheduler_tab(self) -> QWidget:
        """Create the scheduler settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Enable/disable
        enable_group = QGroupBox("Background Jobs")
        enable_layout = QVBoxLayout(enable_group)

        self.enable_scheduler = QCheckBox("Enable background job scheduler")
        self.enable_scheduler.setToolTip("Run scheduled tasks in the background")
        enable_layout.addWidget(self.enable_scheduler)

        layout.addWidget(enable_group)

        # Job intervals
        intervals_group = QGroupBox("Job Intervals")
        intervals_layout = QFormLayout(intervals_group)

        self.deadline_alerts_interval = QSpinBox()
        self.deadline_alerts_interval.setRange(1, 24)
        self.deadline_alerts_interval.setSuffix(" hours")
        intervals_layout.addRow("Deadline Alerts:", self.deadline_alerts_interval)

        self.sync_interval = QSpinBox()
        self.sync_interval.setRange(1, 48)
        self.sync_interval.setSuffix(" hours")
        intervals_layout.addRow("Notion Sync:", self.sync_interval)

        self.verification_hour = QSpinBox()
        self.verification_hour.setRange(0, 23)
        self.verification_hour.setSuffix(":00")
        self.verification_hour.setToolTip("Hour of day to run URL verification")
        intervals_layout.addRow("URL Verification at:", self.verification_hour)

        layout.addWidget(intervals_group)

        # Weekly research
        weekly_group = QGroupBox("Weekly Research")
        weekly_layout = QFormLayout(weekly_group)

        self.weekly_day = QComboBox()
        for day in ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]:
            self.weekly_day.addItem(day, day[:3].lower())
        weekly_layout.addRow("Run on:", self.weekly_day)

        self.weekly_hour = QSpinBox()
        self.weekly_hour.setRange(0, 23)
        self.weekly_hour.setSuffix(":00")
        weekly_layout.addRow("At hour:", self.weekly_hour)

        layout.addWidget(weekly_group)

        layout.addStretch()
        return widget

    def _create_data_tab(self) -> QWidget:
        """Create the data management tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Category data management
        data_group = QGroupBox("Opportunity Categories")
        data_layout = QVBoxLayout(data_group)

        # Category list with counts
        self.category_list = QListWidget()
        self.category_list.setMaximumHeight(200)
        data_layout.addWidget(self.category_list)

        # Refresh button
        refresh_btn = QPushButton("↻ Refresh Counts")
        refresh_btn.clicked.connect(self._refresh_category_counts)
        data_layout.addWidget(refresh_btn)

        # Action buttons
        action_layout = QHBoxLayout()

        self.clear_category_btn = QPushButton("Clear Selected Category")
        self.clear_category_btn.clicked.connect(self._clear_selected_category)
        action_layout.addWidget(self.clear_category_btn)

        self.clear_all_btn = QPushButton("Clear All Data")
        self.clear_all_btn.setStyleSheet("color: #ef4444;")
        self.clear_all_btn.clicked.connect(self._clear_all_data)
        action_layout.addWidget(self.clear_all_btn)

        data_layout.addLayout(action_layout)
        layout.addWidget(data_group)

        # Research files cleanup
        cleanup_group = QGroupBox("Research Files Cleanup")
        cleanup_layout = QVBoxLayout(cleanup_group)

        cleanup_info = QLabel("Remove dated research output files (e.g., residencies_2026-01-13.json)")
        cleanup_info.setWordWrap(True)
        cleanup_layout.addWidget(cleanup_info)

        self.dated_files_label = QLabel("Dated files: 0")
        cleanup_layout.addWidget(self.dated_files_label)

        cleanup_btn = QPushButton("🗑 Clean Up Dated Files")
        cleanup_btn.clicked.connect(self._cleanup_dated_files)
        cleanup_layout.addWidget(cleanup_btn)

        layout.addWidget(cleanup_group)

        # Query history
        query_group = QGroupBox("Query History")
        query_layout = QVBoxLayout(query_group)

        query_info = QLabel("Clear search query history to get fresh query combinations")
        query_info.setWordWrap(True)
        query_layout.addWidget(query_info)

        reset_queries_btn = QPushButton("🔄 Reset Query History")
        reset_queries_btn.clicked.connect(self._reset_query_history)
        query_layout.addWidget(reset_queries_btn)

        layout.addWidget(query_group)

        layout.addStretch()

        # Load initial data
        self._refresh_category_counts()
        self._count_dated_files()

        return widget

    def _refresh_category_counts(self) -> None:
        """Refresh the category list with current counts."""
        self.category_list.clear()

        try:
            from curator_agent.core.database import session_scope
            from curator_agent.core.repositories.opportunities import OpportunityRepository

            with session_scope() as session:
                repo = OpportunityRepository(session)

                # Get counts by type (use actual DB type values)
                categories = [
                    ("residency", "residency"),
                    ("grants", "grant"),
                    ("festivals", "festival"),
                    ("exhibitions", "exhibition"),
                    ("awards", "award"),
                    ("biennales", "biennale"),
                    ("conferences", "conference"),
                    ("art_fairs", "art_fair"),
                    ("fellowships", "fellowship"),
                ]

                for cat_key, cat_type in categories:
                    count = repo.count_by_type(cat_type)
                    item = QListWidgetItem(f"{cat_key}: {count} entries")
                    item.setData(256, cat_type)  # Store type for later
                    self.category_list.addItem(item)

        except Exception as e:
            logger.exception("Failed to refresh category counts")
            self.category_list.addItem(f"Error: {e}")

    def _clear_selected_category(self) -> None:
        """Clear all entries from the selected category."""
        selected = self.category_list.currentItem()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please select a category to clear.")
            return

        cat_type = selected.data(256)
        cat_name = selected.text().split(":")[0]

        reply = QMessageBox.question(
            self,
            "Confirm Clear",
            f"Are you sure you want to delete ALL entries from '{cat_name}'?\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                from curator_agent.core.database import session_scope
                from curator_agent.core.repositories.opportunities import OpportunityRepository

                with session_scope() as session:
                    repo = OpportunityRepository(session)
                    deleted = repo.delete_by_type(cat_type)
                    session.commit()

                QMessageBox.information(
                    self, "Cleared", f"Deleted {deleted} entries from '{cat_name}'."
                )
                self._refresh_category_counts()

            except Exception as e:
                logger.exception("Failed to clear category")
                QMessageBox.critical(self, "Error", f"Failed to clear category:\n\n{e}")

    def _clear_all_data(self) -> None:
        """Clear all opportunity data."""
        reply = QMessageBox.warning(
            self,
            "Confirm Delete All",
            "⚠️ Are you sure you want to delete ALL opportunity data?\n\n"
            "This will remove all opportunities from the database.\n"
            "This cannot be undone!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Double confirm
            reply2 = QMessageBox.question(
                self,
                "Final Confirmation",
                "Type 'DELETE' to confirm you want to delete all data.",
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            )

            if reply2 == QMessageBox.StandardButton.Ok:
                try:
                    from curator_agent.core.database import session_scope
                    from curator_agent.core.repositories.opportunities import OpportunityRepository

                    with session_scope() as session:
                        repo = OpportunityRepository(session)
                        deleted = repo.delete_all()
                        session.commit()

                    QMessageBox.information(
                        self, "Cleared", f"Deleted {deleted} opportunities."
                    )
                    self._refresh_category_counts()

                except Exception as e:
                    logger.exception("Failed to clear all data")
                    QMessageBox.critical(self, "Error", f"Failed to clear data:\n\n{e}")

    def _count_dated_files(self) -> None:
        """Count dated research files."""
        import re

        data_dir = self._config.data_dir / "opportunities"
        if not data_dir.exists():
            self.dated_files_label.setText("Dated files: 0")
            return

        # Pattern for dated files: category_YYYY-MM-DD.json
        pattern = re.compile(r".*_\d{4}-\d{2}-\d{2}\.json$")
        dated_files = [f for f in data_dir.iterdir() if pattern.match(f.name)]
        self.dated_files_label.setText(f"Dated files: {len(dated_files)}")

    def _cleanup_dated_files(self) -> None:
        """Remove dated research files."""
        import re

        data_dir = self._config.data_dir / "opportunities"
        if not data_dir.exists():
            QMessageBox.information(self, "No Files", "No dated files to clean up.")
            return

        pattern = re.compile(r".*_\d{4}-\d{2}-\d{2}\.json$")
        dated_files = [f for f in data_dir.iterdir() if pattern.match(f.name)]

        if not dated_files:
            QMessageBox.information(self, "No Files", "No dated files to clean up.")
            return

        reply = QMessageBox.question(
            self,
            "Confirm Cleanup",
            f"Delete {len(dated_files)} dated research files?\n\n"
            "These are intermediate research outputs that have been merged.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            deleted = 0
            for f in dated_files:
                try:
                    f.unlink()
                    deleted += 1
                except Exception as e:
                    logger.warning(f"Failed to delete {f}: {e}")

            QMessageBox.information(self, "Cleaned Up", f"Deleted {deleted} files.")
            self._count_dated_files()

    def _reset_query_history(self) -> None:
        """Reset the query history file."""
        query_history = self._config.data_dir / "query_history.json"

        reply = QMessageBox.question(
            self,
            "Reset Query History",
            "Reset query history?\n\n"
            "This allows the query generator to reuse query combinations.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                if query_history.exists():
                    query_history.unlink()

                # Create empty history
                import json
                with open(query_history, "w") as f:
                    json.dump({"used_combinations": []}, f)

                QMessageBox.information(
                    self, "Reset Complete", "Query history has been reset."
                )

            except Exception as e:
                logger.exception("Failed to reset query history")
                QMessageBox.critical(self, "Error", f"Failed to reset:\n\n{e}")

    def _create_query_blocks_tab(self) -> QWidget:
        """Create the Query Blocks editor tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Splitter for section list and editor
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Section list
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(8, 8, 4, 8)
        left_layout.setSpacing(4)

        left_label = QLabel("Sections")
        left_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        left_layout.addWidget(left_label)

        self.query_section_list = QListWidget()
        self.query_section_list.currentItemChanged.connect(self._on_query_section_selected)
        left_layout.addWidget(self.query_section_list)

        # Add section info
        info_label = QLabel("Select a section to edit its content")
        info_label.setStyleSheet("color: #6b7280; font-size: 11px;")
        info_label.setWordWrap(True)
        left_layout.addWidget(info_label)

        splitter.addWidget(left_widget)

        # Right: YAML Editor
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(4, 8, 8, 8)
        right_layout.setSpacing(4)

        # Header with section name
        header_layout = QHBoxLayout()
        self.query_section_header = QLabel("query_blocks.yaml")
        self.query_section_header.setStyleSheet("font-weight: bold; font-size: 13px;")
        header_layout.addWidget(self.query_section_header)

        self.query_modified_label = QLabel("")
        self.query_modified_label.setStyleSheet("color: #f59e0b;")
        header_layout.addWidget(self.query_modified_label)
        header_layout.addStretch()
        right_layout.addLayout(header_layout)

        # Editor
        self.query_blocks_editor = QPlainTextEdit()
        self.query_blocks_editor.setPlaceholderText("Select a section to edit...")
        font = QFont("Menlo, Monaco, Consolas, monospace", 12)
        self.query_blocks_editor.setFont(font)
        self.query_blocks_editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.query_blocks_editor.textChanged.connect(self._on_query_blocks_changed)
        self._query_highlighter = YamlHighlighter(self.query_blocks_editor.document())
        right_layout.addWidget(self.query_blocks_editor)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.save_query_blocks_btn = QPushButton("💾 Save Changes")
        self.save_query_blocks_btn.clicked.connect(self._save_query_blocks)
        self.save_query_blocks_btn.setEnabled(False)
        btn_row.addWidget(self.save_query_blocks_btn)

        reload_btn = QPushButton("↻ Reload")
        reload_btn.clicked.connect(self._reload_query_blocks)
        btn_row.addWidget(reload_btn)

        btn_row.addStretch()

        open_external_btn = QPushButton("📂 Open in Editor")
        open_external_btn.clicked.connect(self._open_query_blocks_external)
        btn_row.addWidget(open_external_btn)

        right_layout.addLayout(btn_row)

        splitter.addWidget(right_widget)
        splitter.setSizes([200, 550])

        layout.addWidget(splitter)

        # Load sections
        self._load_query_sections()

        return widget

    def _create_agent_commands_tab(self) -> QWidget:
        """Create the Agent Commands editor tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Splitter for file list and editor
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Agent command files
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(8, 8, 4, 8)
        left_layout.setSpacing(4)

        left_label = QLabel("Agent Commands")
        left_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        left_layout.addWidget(left_label)

        self.agent_command_list = QListWidget()
        self.agent_command_list.currentItemChanged.connect(self._on_agent_command_selected)
        left_layout.addWidget(self.agent_command_list)

        # Info
        info_label = QLabel("Claude Code research command templates")
        info_label.setStyleSheet("color: #6b7280; font-size: 11px;")
        info_label.setWordWrap(True)
        left_layout.addWidget(info_label)

        splitter.addWidget(left_widget)

        # Right: Markdown Editor
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(4, 8, 8, 8)
        right_layout.setSpacing(4)

        # Header
        header_layout = QHBoxLayout()
        self.agent_command_header = QLabel("Select a command file")
        self.agent_command_header.setStyleSheet("font-weight: bold; font-size: 13px;")
        header_layout.addWidget(self.agent_command_header)

        self.agent_modified_label = QLabel("")
        self.agent_modified_label.setStyleSheet("color: #f59e0b;")
        header_layout.addWidget(self.agent_modified_label)
        header_layout.addStretch()
        right_layout.addLayout(header_layout)

        # Editor
        self.agent_command_editor = QPlainTextEdit()
        self.agent_command_editor.setPlaceholderText("Select a command file to edit...")
        font = QFont("Menlo, Monaco, Consolas, monospace", 12)
        self.agent_command_editor.setFont(font)
        self.agent_command_editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.agent_command_editor.textChanged.connect(self._on_agent_command_changed)
        self._markdown_highlighter = MarkdownHighlighter(self.agent_command_editor.document())
        right_layout.addWidget(self.agent_command_editor)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.save_agent_command_btn = QPushButton("💾 Save Changes")
        self.save_agent_command_btn.clicked.connect(self._save_agent_command)
        self.save_agent_command_btn.setEnabled(False)
        btn_row.addWidget(self.save_agent_command_btn)

        reload_btn = QPushButton("↻ Reload")
        reload_btn.clicked.connect(self._reload_agent_command)
        btn_row.addWidget(reload_btn)

        btn_row.addStretch()

        open_external_btn = QPushButton("📂 Open in Editor")
        open_external_btn.clicked.connect(self._open_agent_command_external)
        btn_row.addWidget(open_external_btn)

        right_layout.addLayout(btn_row)

        splitter.addWidget(right_widget)
        splitter.setSizes([200, 550])

        layout.addWidget(splitter)

        # Load agent files
        self._load_agent_command_files()

        return widget

    # ===== Query Blocks Methods =====

    def _load_query_sections(self) -> None:
        """Load query block sections into the list."""
        self.query_section_list.clear()

        # Define sections in query_blocks.yaml
        sections = [
            ("Full File", "full", "Edit the complete file"),
            ("Keywords", "keywords", "Search keyword groups"),
            ("Locations", "locations", "City and region lists"),
            ("Timing", "timing", "Date and timing options"),
            ("Event Types", "event_types", "Opportunity type definitions"),
            ("Platforms", "platforms", "Site operator targets"),
            ("Career Stage", "career_stage", "Artist career modifiers"),
            ("Templates", "templates", "Query pattern templates"),
        ]

        for name, section_id, tooltip in sections:
            item = QListWidgetItem(name)
            item.setData(256, section_id)
            item.setToolTip(tooltip)
            self.query_section_list.addItem(item)

        # Select "Full File" by default
        self.query_section_list.setCurrentRow(0)

    def _on_query_section_selected(self, current, previous) -> None:
        """Handle section selection."""
        if self._query_blocks_modified:
            reply = QMessageBox.question(
                self,
                "Unsaved Changes",
                "You have unsaved changes. Discard them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                self.query_section_list.blockSignals(True)
                self.query_section_list.setCurrentItem(previous)
                self.query_section_list.blockSignals(False)
                return

        if not current:
            return

        section_id = current.data(256)
        self._load_query_section_content(section_id)

    def _load_query_section_content(self, section_id: str) -> None:
        """Load content for the selected section."""
        query_blocks_path = self._config.data_dir / "query_blocks.yaml"

        if not query_blocks_path.exists():
            self.query_blocks_editor.setPlainText("# query_blocks.yaml not found")
            return

        try:
            with open(query_blocks_path) as f:
                content = f.read()

            if section_id == "full":
                # Show full file
                self.query_section_header.setText("query_blocks.yaml (Full File)")
                self.query_blocks_editor.blockSignals(True)
                self.query_blocks_editor.setPlainText(content)
                self.query_blocks_editor.blockSignals(False)
            else:
                # Extract specific section
                import yaml

                self.query_section_header.setText(f"query_blocks.yaml → {section_id}")

                # Parse all documents
                docs = list(yaml.safe_load_all(content))
                section_content = None

                for doc in docs:
                    if doc and isinstance(doc, dict) and section_id in doc:
                        section_content = doc[section_id]
                        break

                if section_content:
                    # Convert back to YAML for editing
                    section_yaml = yaml.dump(
                        {section_id: section_content},
                        default_flow_style=False,
                        allow_unicode=True,
                        sort_keys=False,
                    )
                    self.query_blocks_editor.blockSignals(True)
                    self.query_blocks_editor.setPlainText(section_yaml)
                    self.query_blocks_editor.blockSignals(False)
                else:
                    self.query_blocks_editor.blockSignals(True)
                    self.query_blocks_editor.setPlainText(f"# Section '{section_id}' not found")
                    self.query_blocks_editor.blockSignals(False)

            self._query_blocks_modified = False
            self.query_modified_label.setText("")
            self.save_query_blocks_btn.setEnabled(False)

        except Exception as e:
            logger.exception("Failed to load query blocks")
            self.query_blocks_editor.setPlainText(f"# Error loading file: {e}")

    def _on_query_blocks_changed(self) -> None:
        """Handle query blocks editor content change."""
        if not self._query_blocks_modified:
            self._query_blocks_modified = True
            self.query_modified_label.setText("(modified)")
            self.save_query_blocks_btn.setEnabled(True)

    def _save_query_blocks(self) -> None:
        """Save query blocks changes."""
        current = self.query_section_list.currentItem()
        if not current:
            return

        section_id = current.data(256)
        query_blocks_path = self._config.data_dir / "query_blocks.yaml"
        new_content = self.query_blocks_editor.toPlainText()

        try:
            if section_id == "full":
                # Validate YAML first
                import yaml

                list(yaml.safe_load_all(new_content))

                # Save full file
                with open(query_blocks_path, "w") as f:
                    f.write(new_content)
            else:
                # For section editing, we need to merge back
                import yaml

                # Parse new section content
                new_section = yaml.safe_load(new_content)

                # Read existing file
                with open(query_blocks_path) as f:
                    full_content = f.read()

                # Parse all documents
                docs = list(yaml.safe_load_all(full_content))

                # Update the section in the appropriate document
                updated = False
                for i, doc in enumerate(docs):
                    if doc and isinstance(doc, dict) and section_id in doc:
                        doc[section_id] = new_section[section_id]
                        updated = True
                        break

                if not updated:
                    QMessageBox.warning(
                        self, "Section Not Found", f"Could not find section '{section_id}' to update."
                    )
                    return

                # Write back all documents
                with open(query_blocks_path, "w") as f:
                    # Write header comment
                    f.write("# Query Building Blocks for Dynamic Search Generation\n")
                    f.write("# Used by scripts/generate_queries.py to create varied search queries\n")
                    f.write("# Each research run randomly combines elements to maximize discovery\n\n")

                    for doc in docs:
                        if doc:
                            f.write("---\n\n")
                            yaml.dump(doc, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
                            f.write("\n")

            self._query_blocks_modified = False
            self.query_modified_label.setText("")
            self.save_query_blocks_btn.setEnabled(False)

            QMessageBox.information(self, "Saved", "Query blocks saved successfully.")

        except Exception as e:
            logger.exception("Failed to save query blocks")
            QMessageBox.critical(self, "Error", f"Failed to save:\n\n{e}")

    def _reload_query_blocks(self) -> None:
        """Reload query blocks from file."""
        if self._query_blocks_modified:
            reply = QMessageBox.question(
                self,
                "Unsaved Changes",
                "You have unsaved changes. Discard them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                return

        current = self.query_section_list.currentItem()
        if current:
            section_id = current.data(256)
            self._load_query_section_content(section_id)

    def _open_query_blocks_external(self) -> None:
        """Open query_blocks.yaml in external editor."""
        import subprocess
        import sys

        path = self._config.data_dir / "query_blocks.yaml"
        if not path.exists():
            QMessageBox.warning(self, "File Not Found", f"File not found:\n{path}")
            return

        if sys.platform == "darwin":
            subprocess.run(["open", str(path)])
        elif sys.platform == "win32":
            subprocess.run(["notepad", str(path)])
        else:
            subprocess.run(["xdg-open", str(path)])

    # ===== Agent Commands Methods =====

    def _load_agent_command_files(self) -> None:
        """Load agent command files into the list."""
        self.agent_command_list.clear()

        # Command files are in the project .claude/commands/ directory
        project_dir = Path(__file__).parent.parent.parent.parent
        commands_dir = project_dir / ".claude" / "commands"

        if not commands_dir.exists():
            self.agent_command_list.addItem("Commands directory not found")
            return

        # Find all research-*.md files
        research_files = sorted(commands_dir.glob("research-*.md"))

        for file_path in research_files:
            # Extract agent name from filename
            agent_name = file_path.stem.replace("research-", "")
            item = QListWidgetItem(agent_name)
            item.setData(256, str(file_path))
            item.setToolTip(str(file_path))
            self.agent_command_list.addItem(item)

    def _on_agent_command_selected(self, current, previous) -> None:
        """Handle agent command file selection."""
        if self._agent_command_modified:
            reply = QMessageBox.question(
                self,
                "Unsaved Changes",
                "You have unsaved changes. Discard them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                self.agent_command_list.blockSignals(True)
                self.agent_command_list.setCurrentItem(previous)
                self.agent_command_list.blockSignals(False)
                return

        if not current:
            return

        file_path = current.data(256)
        self._load_agent_command_content(file_path)

    def _load_agent_command_content(self, file_path: str) -> None:
        """Load content for the selected agent command file."""
        path = Path(file_path)
        self._current_agent_file = file_path

        if not path.exists():
            self.agent_command_editor.setPlainText(f"# File not found: {file_path}")
            return

        try:
            with open(path) as f:
                content = f.read()

            self.agent_command_header.setText(path.name)
            self.agent_command_editor.blockSignals(True)
            self.agent_command_editor.setPlainText(content)
            self.agent_command_editor.blockSignals(False)

            self._agent_command_modified = False
            self.agent_modified_label.setText("")
            self.save_agent_command_btn.setEnabled(False)

        except Exception as e:
            logger.exception("Failed to load agent command")
            self.agent_command_editor.setPlainText(f"# Error loading file: {e}")

    def _on_agent_command_changed(self) -> None:
        """Handle agent command editor content change."""
        if not self._agent_command_modified:
            self._agent_command_modified = True
            self.agent_modified_label.setText("(modified)")
            self.save_agent_command_btn.setEnabled(True)

    def _save_agent_command(self) -> None:
        """Save agent command changes."""
        if not self._current_agent_file:
            QMessageBox.warning(self, "No File", "No file selected to save.")
            return

        path = Path(self._current_agent_file)
        new_content = self.agent_command_editor.toPlainText()

        try:
            with open(path, "w") as f:
                f.write(new_content)

            self._agent_command_modified = False
            self.agent_modified_label.setText("")
            self.save_agent_command_btn.setEnabled(False)

            QMessageBox.information(self, "Saved", f"Command file saved: {path.name}")

        except Exception as e:
            logger.exception("Failed to save agent command")
            QMessageBox.critical(self, "Error", f"Failed to save:\n\n{e}")

    def _reload_agent_command(self) -> None:
        """Reload agent command from file."""
        if self._agent_command_modified:
            reply = QMessageBox.question(
                self,
                "Unsaved Changes",
                "You have unsaved changes. Discard them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                return

        if self._current_agent_file:
            self._load_agent_command_content(self._current_agent_file)

    def _open_agent_command_external(self) -> None:
        """Open agent command in external editor."""
        import subprocess
        import sys

        if not self._current_agent_file:
            QMessageBox.warning(self, "No File", "No file selected.")
            return

        path = Path(self._current_agent_file)
        if not path.exists():
            QMessageBox.warning(self, "File Not Found", f"File not found:\n{path}")
            return

        if sys.platform == "darwin":
            subprocess.run(["open", str(path)])
        elif sys.platform == "win32":
            subprocess.run(["notepad", str(path)])
        else:
            subprocess.run(["xdg-open", str(path)])

    def _load_settings(self) -> None:
        """Load current settings into UI."""
        # General
        self.data_dir.setText(str(self._config.data_dir))
        self.window_width.setValue(self._config.ui.window_width)
        self.window_height.setValue(self._config.ui.window_height)
        self._set_combo_by_data(self.theme_combo, self._config.ui.theme)
        self.show_tray.setChecked(self._config.ui.show_system_tray)
        self.start_minimized.setChecked(self._config.ui.start_minimized)

        # Research
        self.concurrent_requests.setValue(self._config.research.max_concurrent_requests)
        self.requests_per_minute.setValue(self._config.research.requests_per_minute)
        self.request_timeout.setValue(self._config.research.request_timeout)
        self.high_relevance_min.setValue(int(self._config.research.high_relevance_min * 100))
        self.medium_relevance_min.setValue(int(self._config.research.medium_relevance_min * 100))

        # Notion
        notion_key = self._config.get_api_key("notion")
        if notion_key:
            self.notion_api_key.setText(notion_key)
        self.opportunities_db.setText(self._config.notion.opportunities_db)
        self.sources_db.setText(self._config.notion.sources_db)

        # Claude
        claude_key = self._config.get_api_key("claude")
        if claude_key:
            self.claude_api_key.setText(claude_key)
        self._set_combo_by_data(self.claude_model, self._config.claude.model)
        self.max_tokens.setValue(self._config.claude.max_tokens)

        # Scheduler
        self.enable_scheduler.setChecked(True)  # Always enabled for now
        self.deadline_alerts_interval.setValue(self._config.scheduler.deadline_alerts_interval_hours)
        self.sync_interval.setValue(self._config.scheduler.notion_sync_interval_hours)
        self.verification_hour.setValue(self._config.scheduler.url_verification_hour)
        self._set_combo_by_data(self.weekly_day, self._config.scheduler.weekly_research_day)
        self.weekly_hour.setValue(self._config.scheduler.weekly_research_hour)

    def _save_settings(self) -> None:
        """Save settings to config."""
        try:
            # Save API keys to keyring
            if self.notion_api_key.text():
                self._config.set_api_key("notion", self.notion_api_key.text())

            if self.claude_api_key.text():
                self._config.set_api_key("claude", self.claude_api_key.text())

            # Create/update .env file for other settings
            env_path = APP_DIR / ".env"
            env_lines = []

            # Read existing env file
            if env_path.exists():
                with open(env_path) as f:
                    env_lines = f.readlines()

            # Update values
            updates = {
                "UI_WINDOW_WIDTH": str(self.window_width.value()),
                "UI_WINDOW_HEIGHT": str(self.window_height.value()),
                "UI_THEME": self.theme_combo.currentData(),
                "UI_SHOW_SYSTEM_TRAY": str(self.show_tray.isChecked()).lower(),
                "UI_START_MINIMIZED": str(self.start_minimized.isChecked()).lower(),
                "RESEARCH_MAX_CONCURRENT_REQUESTS": str(self.concurrent_requests.value()),
                "RESEARCH_REQUESTS_PER_MINUTE": str(self.requests_per_minute.value()),
                "RESEARCH_REQUEST_TIMEOUT": str(self.request_timeout.value()),
                "RESEARCH_HIGH_RELEVANCE_MIN": str(self.high_relevance_min.value() / 100),
                "RESEARCH_MEDIUM_RELEVANCE_MIN": str(self.medium_relevance_min.value() / 100),
                "ANTHROPIC_MODEL": self.claude_model.currentData(),
                "ANTHROPIC_MAX_TOKENS": str(self.max_tokens.value()),
                "SCHEDULER_DEADLINE_ALERTS_INTERVAL_HOURS": str(self.deadline_alerts_interval.value()),
                "SCHEDULER_NOTION_SYNC_INTERVAL_HOURS": str(self.sync_interval.value()),
                "SCHEDULER_URL_VERIFICATION_HOUR": str(self.verification_hour.value()),
                "SCHEDULER_WEEKLY_RESEARCH_DAY": self.weekly_day.currentData(),
                "SCHEDULER_WEEKLY_RESEARCH_HOUR": str(self.weekly_hour.value()),
            }

            # Merge updates into existing lines
            existing_keys = set()
            new_lines = []
            for line in env_lines:
                key = line.split("=")[0].strip() if "=" in line else ""
                if key in updates:
                    new_lines.append(f"{key}={updates[key]}\n")
                    existing_keys.add(key)
                else:
                    new_lines.append(line)

            # Add new keys
            for key, value in updates.items():
                if key not in existing_keys:
                    new_lines.append(f"{key}={value}\n")

            # Write back
            with open(env_path, "w") as f:
                f.writelines(new_lines)

            # Reload config
            reload_config()

            self.settings_changed.emit()

            QMessageBox.information(
                self,
                "Settings Saved",
                "Settings have been saved. Some changes may require restarting the application.",
            )
            self.accept()

        except Exception as e:
            logger.exception("Failed to save settings")
            QMessageBox.critical(self, "Error", f"Failed to save settings:\n\n{e}")

    def _reset_to_defaults(self) -> None:
        """Reset settings to defaults."""
        reply = QMessageBox.question(
            self,
            "Reset Settings",
            "Are you sure you want to reset all settings to defaults?\n\nThis will not affect API keys.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Reset UI fields to defaults
            self.window_width.setValue(1200)
            self.window_height.setValue(800)
            self._set_combo_by_data(self.theme_combo, "system")
            self.show_tray.setChecked(True)
            self.start_minimized.setChecked(False)

            self.concurrent_requests.setValue(5)
            self.requests_per_minute.setValue(30)
            self.request_timeout.setValue(30)
            self.high_relevance_min.setValue(70)
            self.medium_relevance_min.setValue(40)

            self.max_tokens.setValue(4096)

            self.deadline_alerts_interval.setValue(1)
            self.sync_interval.setValue(6)
            self.verification_hour.setValue(3)
            self._set_combo_by_data(self.weekly_day, "sun")
            self.weekly_hour.setValue(2)

    def _browse_data_dir(self) -> None:
        """Browse for data directory."""
        path = QFileDialog.getExistingDirectory(
            self,
            "Select Data Directory",
            str(self._config.data_dir),
        )
        if path:
            self.data_dir.setText(path)

    def _open_data_dir(self) -> None:
        """Open data directory in file manager."""
        import subprocess
        import sys

        path = self._config.data_dir
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)])
        elif sys.platform == "win32":
            subprocess.run(["explorer", str(path)])
        else:
            subprocess.run(["xdg-open", str(path)])

    def _toggle_notion_key_visibility(self, visible: bool) -> None:
        """Toggle Notion API key visibility."""
        self.notion_api_key.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )
        self.show_notion_key.setText("Hide" if visible else "Show")

    def _toggle_claude_key_visibility(self, visible: bool) -> None:
        """Toggle Claude API key visibility."""
        self.claude_api_key.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )
        self.show_claude_key.setText("Hide" if visible else "Show")

    def _test_notion_connection(self) -> None:
        """Test Notion API connection."""
        api_key = self.notion_api_key.text()
        if not api_key:
            QMessageBox.warning(self, "No API Key", "Please enter a Notion API key first.")
            return

        try:
            from notion_client import Client

            client = Client(auth=api_key)
            # Try to get user info
            client.users.me()

            QMessageBox.information(
                self, "Connection Successful", "Successfully connected to Notion API."
            )
        except Exception as e:
            QMessageBox.critical(
                self, "Connection Failed", f"Failed to connect to Notion:\n\n{e}"
            )

    def _test_claude_connection(self) -> None:
        """Test Claude API connection."""
        api_key = self.claude_api_key.text()
        if not api_key:
            QMessageBox.warning(self, "No API Key", "Please enter a Claude API key first.")
            return

        try:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
            # Send a minimal test request
            response = client.messages.create(
                model=self.claude_model.currentData(),
                max_tokens=10,
                messages=[{"role": "user", "content": "Hi"}],
            )

            QMessageBox.information(
                self, "Connection Successful", "Successfully connected to Claude API."
            )
        except Exception as e:
            QMessageBox.critical(
                self, "Connection Failed", f"Failed to connect to Claude:\n\n{e}"
            )

    def _set_combo_by_data(self, combo: QComboBox, data: str) -> None:
        """Set combo box selection by data value."""
        for i in range(combo.count()):
            if combo.itemData(i) == data:
                combo.setCurrentIndex(i)
                return
