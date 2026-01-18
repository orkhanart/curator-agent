"""Research panel widget for running and monitoring research."""

import logging
from typing import Any, Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from curator_agent.core.database import session_scope
from curator_agent.research.engine import ResearchEngine, ResearchResult
from curator_agent.research.query_generator import QueryGenerator
from curator_agent.ui.components.icon_button import IconButton
from curator_agent.ui.components.log_terminal import LogTerminalWidget, QtLogHandler


class ResearchWorker(QThread):
    """Worker thread for running research."""

    progress = Signal(str, int, int)  # message, current, total
    category_complete = Signal(str, dict)  # category, stats
    log_message = Signal(str, str)  # level, message
    finished = Signal(list)  # list of ResearchResult

    def __init__(
        self,
        categories: list[str],
        use_claude: bool = True,
        use_scraping: bool = True,
        month_filter: str = "all",
        region_filter: str = "all",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.categories = categories
        self.use_claude = use_claude
        self.use_scraping = use_scraping
        self.month_filter = month_filter
        self.region_filter = region_filter
        self._is_cancelled = False
        self._logger = logging.getLogger("curator_agent.research.worker")

    def _log(self, level: str, message: str) -> None:
        """Emit a log message signal and log to file."""
        self.log_message.emit(level, message)
        log_fn = getattr(self._logger, level.lower(), self._logger.info)
        log_fn(message)

    def run(self) -> None:
        """Run research in background thread."""
        results = []

        self._log("INFO", f"Starting research for {len(self.categories)} categories")
        self._log("INFO", f"Claude API: {'enabled' if self.use_claude else 'disabled'}, "
                         f"Web scraping: {'enabled' if self.use_scraping else 'disabled'}")
        if self.month_filter != "all":
            self._log("INFO", f"Month filter: {self.month_filter.title()}")
        if self.region_filter != "all":
            self._log("INFO", f"Region filter: {self.region_filter.replace('_', ' ').title()}")

        with session_scope() as session:
            engine = ResearchEngine(session)

            for i, category in enumerate(self.categories):
                if self._is_cancelled:
                    self._log("WARNING", "Research cancelled by user")
                    break

                self._log("INFO", f"[{i+1}/{len(self.categories)}] Starting category: {category}")
                self.progress.emit(
                    f"Researching {category}...",
                    i,
                    len(self.categories),
                )

                try:
                    result = engine.research_category_sync(
                        category,
                        use_claude=self.use_claude,
                        use_scraping=self.use_scraping,
                        query_count=5,
                        month_filter=self.month_filter,
                        region_filter=self.region_filter,
                    )
                    results.append(result)

                    self._log("INFO", f"[{category}] Found: {result.found}, "
                                     f"Added: {result.added}, Duplicates: {result.duplicates}, "
                                     f"Errors: {result.errors}")

                    self.category_complete.emit(category, {
                        "found": result.found,
                        "added": result.added,
                        "duplicates": result.duplicates,
                    })

                except Exception as e:
                    self._log("ERROR", f"[{category}] Failed: {str(e)}")
                    self.category_complete.emit(category, {"error": str(e)})

        total_found = sum(r.found for r in results)
        total_added = sum(r.added for r in results)
        self._log("INFO", f"Research complete! Total found: {total_found}, added: {total_added}")

        self.finished.emit(results)

    def cancel(self) -> None:
        """Cancel the research."""
        self._is_cancelled = True


class ResearchPanel(QWidget):
    """Panel for configuring and running research."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._worker: Optional[ResearchWorker] = None
        self._log_handler: Optional[QtLogHandler] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI layout."""
        layout = QVBoxLayout(self)

        # Configuration section
        config_group = QGroupBox("Research Configuration")
        config_layout = QVBoxLayout(config_group)

        # Category selector
        cat_layout = QHBoxLayout()
        cat_layout.addWidget(QLabel("Category:"))

        self.category_combo = QComboBox()
        self.category_combo.addItem("All Categories", "all")
        for category in QueryGenerator.get_categories():
            self.category_combo.addItem(category.replace("-", " ").title(), category)
        cat_layout.addWidget(self.category_combo)

        config_layout.addLayout(cat_layout)

        # Month and Region filters
        filter_layout = QHBoxLayout()

        # Month filter
        filter_layout.addWidget(QLabel("Month:"))
        self.month_combo = QComboBox()
        self.month_combo.addItem("All Months", "all")
        for month in ["january", "february", "march", "april", "may", "june",
                      "july", "august", "september", "october", "november", "december"]:
            self.month_combo.addItem(month.title(), month)
        filter_layout.addWidget(self.month_combo)

        filter_layout.addSpacing(20)

        # Region filter
        filter_layout.addWidget(QLabel("Region:"))
        self.region_combo = QComboBox()
        self.region_combo.addItem("All Regions", "all")
        for region, label in [
            ("europe", "Europe"),
            ("north_america", "North America"),
            ("asia", "Asia"),
            ("gulf", "Gulf States"),
            ("mena", "MENA"),
            ("latin_america", "Latin America"),
            ("oceania", "Oceania"),
            ("africa", "Africa"),
        ]:
            self.region_combo.addItem(label, region)
        filter_layout.addWidget(self.region_combo)

        filter_layout.addStretch()
        config_layout.addLayout(filter_layout)

        # Options
        options_layout = QHBoxLayout()

        self.use_claude_cb = QCheckBox("Use Claude API")
        self.use_claude_cb.setChecked(True)
        options_layout.addWidget(self.use_claude_cb)

        self.use_scraping_cb = QCheckBox("Use Web Scraping")
        self.use_scraping_cb.setChecked(True)
        options_layout.addWidget(self.use_scraping_cb)

        options_layout.addStretch()
        config_layout.addLayout(options_layout)

        layout.addWidget(config_group)

        # Control buttons
        button_layout = QHBoxLayout()

        self.start_btn = QPushButton("Start Research")
        self.start_btn.clicked.connect(self._on_start)
        button_layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop)
        button_layout.addWidget(self.stop_btn)

        button_layout.addStretch()

        layout.addLayout(button_layout)

        # Progress section
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout(progress_group)

        self.progress_label = QLabel("Ready to start research")
        progress_layout.addWidget(self.progress_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)

        layout.addWidget(progress_group)

        # Splitter for results and logs
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Results section
        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout(results_group)

        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setMaximumHeight(150)
        results_layout.addWidget(self.results_text)

        splitter.addWidget(results_group)

        # Log terminal section
        log_group = QGroupBox("Activity Log")
        log_layout = QVBoxLayout(log_group)

        self.log_terminal = LogTerminalWidget()
        log_layout.addWidget(self.log_terminal)

        splitter.addWidget(log_group)

        # Set initial sizes (30% results, 70% logs)
        splitter.setSizes([150, 350])

        layout.addWidget(splitter, stretch=1)

        # Bottom bar with stats
        bottom_layout = QHBoxLayout()

        bottom_layout.addStretch()

        # Right side: stats summary
        self.stats_label = QLabel("")
        bottom_layout.addWidget(self.stats_label)

        layout.addLayout(bottom_layout)

        # Attach log terminal to research logger
        self._log_handler = self.log_terminal.attach_to_logger("curator_agent.research")

    def start_all(self) -> None:
        """Start research for all categories."""
        self.category_combo.setCurrentIndex(0)
        self._on_start()

    def start_category(self, category: str) -> None:
        """Start research for a specific category."""
        # Find and select the category
        for i in range(self.category_combo.count()):
            if self.category_combo.itemData(i) == category:
                self.category_combo.setCurrentIndex(i)
                break
        self._on_start()

    def _on_start(self) -> None:
        """Start research."""
        if self._worker and self._worker.isRunning():
            return

        # Get selected category
        selected = self.category_combo.currentData()
        if selected == "all":
            categories = QueryGenerator.get_categories()
        else:
            categories = [selected]

        # Clear results and log
        self.results_text.clear()
        self.log_terminal.clear()
        self.progress_bar.setValue(0)
        self.stats_label.setText("")

        # Log startup
        self.log_terminal.append_info("=" * 50)
        self.log_terminal.append_info(f"Starting research for: {', '.join(categories)}")
        self.log_terminal.append_info("=" * 50)

        # Start worker
        self._worker = ResearchWorker(
            categories=categories,
            use_claude=self.use_claude_cb.isChecked(),
            use_scraping=self.use_scraping_cb.isChecked(),
            month_filter=self.month_combo.currentData(),
            region_filter=self.region_combo.currentData(),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.category_complete.connect(self._on_category_complete)
        self._worker.log_message.connect(self._on_log_message)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

        # Update UI
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_label.setText("Starting research...")

    def _on_stop(self) -> None:
        """Stop research."""
        self.log_terminal.append_info("Stopping research...")

        if self._worker:
            self._worker.cancel()
            self._worker.wait()
            self._worker = None

        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_label.setText("Research cancelled")
        self.log_terminal.append_info("Research cancelled by user")

    def _on_progress(self, message: str, current: int, total: int) -> None:
        """Handle progress update."""
        self.progress_label.setText(message)
        if total > 0:
            self.progress_bar.setValue(int(100 * current / total))

    def _on_log_message(self, level: str, message: str) -> None:
        """Handle log message from worker."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_terminal._append_colored_line(timestamp, level, "worker", message)

    def _on_category_complete(self, category: str, stats: dict) -> None:
        """Handle category completion."""
        from curator_agent.research.entity_router import get_entity_type

        entity_type = get_entity_type(category).value

        if "error" in stats:
            self.results_text.append(f"❌ {category} ({entity_type}): {stats['error']}")
        else:
            self.results_text.append(
                f"✅ {category} → {entity_type}: {stats['added']} added, "
                f"{stats['duplicates']} duplicates, {stats['found']} found"
            )

    def _on_finished(self, results: list) -> None:
        """Handle research completion."""
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setValue(100)
        self.progress_label.setText("Research complete!")

        # Calculate totals
        total_found = sum(r.found for r in results)
        total_added = sum(r.added for r in results)
        total_duplicates = sum(r.duplicates for r in results)
        total_errors = sum(r.errors for r in results)

        self.stats_label.setText(
            f"Total: {total_found} found, {total_added} added, {total_duplicates} duplicates"
        )

        self.results_text.append("")
        self.results_text.append("=" * 40)
        self.results_text.append(f"SUMMARY: {len(results)} categories processed")
        self.results_text.append(f"Found: {total_found} | Added: {total_added} | Duplicates: {total_duplicates}")

        # Log completion summary
        self.log_terminal.append_info("=" * 50)
        self.log_terminal.append_info("RESEARCH COMPLETE")
        self.log_terminal.append_info(f"Categories: {len(results)} | Found: {total_found} | "
                                      f"Added: {total_added} | Duplicates: {total_duplicates} | "
                                      f"Errors: {total_errors}")
        self.log_terminal.append_info("=" * 50)

        self._worker = None
