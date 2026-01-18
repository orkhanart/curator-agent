"""Import dialog for importing data from files."""

import json
from pathlib import Path
from typing import Any, Optional

import yaml
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Application, Directory, Opportunity, Source
from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.sources import DirectoryRepository, SourceRepository

logger = get_logger("ui.dialogs.import_dialog")


class ImportWorker(QThread):
    """Background worker for import operations."""

    progress = Signal(int, int)  # current, total
    finished = Signal(int, int)  # imported, failed
    error = Signal(str)
    log = Signal(str)  # Log messages

    def __init__(
        self,
        file_path: Path,
        import_type: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.file_path = file_path
        self.import_type = import_type

    def run(self) -> None:
        """Run the import operation."""
        try:
            # Load file
            self.log.emit(f"Loading {self.file_path.name}...")
            data = self._load_file()

            if not data:
                self.error.emit("No data found in file")
                return

            # Determine data type and import
            if self.import_type == "opportunities":
                imported, failed = self._import_opportunities(data)
            elif self.import_type == "sources":
                imported, failed = self._import_sources(data)
            elif self.import_type == "applications":
                imported, failed = self._import_applications(data)
            elif self.import_type == "directories":
                imported, failed = self._import_directories(data)
            else:
                self.error.emit(f"Unknown import type: {self.import_type}")
                return

            self.finished.emit(imported, failed)

        except Exception as e:
            logger.exception("Import failed")
            self.error.emit(str(e))

    def _load_file(self) -> Any:
        """Load data from file based on extension."""
        suffix = self.file_path.suffix.lower()

        with open(self.file_path, encoding="utf-8") as f:
            if suffix == ".json":
                return json.load(f)
            elif suffix in (".yaml", ".yml"):
                return yaml.safe_load(f)
            else:
                raise ValueError(f"Unsupported file format: {suffix}")

    def _import_opportunities(self, data: Any) -> tuple[int, int]:
        """Import opportunities from data."""
        # Handle both list and dict with 'opportunities' key
        if isinstance(data, dict):
            items = data.get("opportunities", data.get("items", []))
        else:
            items = data

        if not isinstance(items, list):
            items = [items]

        imported = 0
        failed = 0
        total = len(items)

        with session_scope() as session:
            repo = OpportunityRepository(session)

            for i, item in enumerate(items):
                try:
                    self.progress.emit(i + 1, total)

                    # Check for existing
                    existing = repo.find_duplicates(
                        item.get("title", ""),
                        item.get("org_name"),
                        item.get("source_url"),
                    )

                    if existing:
                        self.log.emit(f"Skipping duplicate: {item.get('title')}")
                        continue

                    # Create opportunity
                    opp = Opportunity(
                        id=item.get("id", self._generate_id()),
                        title=item.get("title", "Untitled"),
                        type=item.get("type", "unknown"),
                        org_name=item.get("org_name") or item.get("organization"),
                        org_url=item.get("org_url"),
                        org_location=item.get("org_location") or item.get("location"),
                        org_country=item.get("org_country") or item.get("country"),
                        description=item.get("description"),
                        source_url=item.get("source_url") or item.get("url"),
                        relevance_score=float(item.get("relevance_score", 0.5)),
                        status=item.get("status", "new"),
                    )

                    # Handle deadline
                    if item.get("deadline"):
                        from curator_agent.utils.date_parser import parse_deadline_date
                        opp.deadline = parse_deadline_date(item["deadline"])

                    repo.create(opp)
                    imported += 1
                    self.log.emit(f"Imported: {opp.title}")

                except Exception as e:
                    failed += 1
                    self.log.emit(f"Failed: {item.get('title', 'unknown')} - {e}")
                    logger.warning(f"Failed to import item: {e}")

        return imported, failed

    def _import_sources(self, data: Any) -> tuple[int, int]:
        """Import sources from data."""
        if isinstance(data, dict):
            items = data.get("sources", data.get("items", []))
        else:
            items = data

        if not isinstance(items, list):
            items = [items]

        imported = 0
        failed = 0
        total = len(items)

        with session_scope() as session:
            repo = SourceRepository(session)

            for i, item in enumerate(items):
                try:
                    self.progress.emit(i + 1, total)

                    # Check for existing by URL
                    existing = repo.get_by_url(item.get("url", ""))
                    if existing:
                        self.log.emit(f"Skipping existing: {item.get('name')}")
                        continue

                    source = Source(
                        name=item.get("name", "Untitled"),
                        url=item.get("url", ""),
                        category=item.get("category"),
                        verified=item.get("verified", False),
                    )

                    # Handle region as JSON
                    if item.get("region"):
                        if isinstance(item["region"], list):
                            source.region = json.dumps(item["region"])
                        else:
                            source.region = json.dumps([item["region"]])

                    repo.create(source)
                    imported += 1
                    self.log.emit(f"Imported: {source.name}")

                except Exception as e:
                    failed += 1
                    self.log.emit(f"Failed: {item.get('name', 'unknown')} - {e}")

        return imported, failed

    def _import_applications(self, data: Any) -> tuple[int, int]:
        """Import applications from data."""
        if isinstance(data, dict):
            items = data.get("applications", data.get("items", []))
        else:
            items = data

        if not isinstance(items, list):
            items = [items]

        imported = 0
        failed = 0
        total = len(items)

        with session_scope() as session:
            repo = ApplicationRepository(session)

            for i, item in enumerate(items):
                try:
                    self.progress.emit(i + 1, total)

                    app = Application(
                        opportunity_id=item.get("opportunity_id"),
                        opportunity_name=item.get("opportunity_name") or item.get("name"),
                        organization=item.get("organization"),
                        status=item.get("status", "researching"),
                        notes=item.get("notes"),
                    )

                    # Handle deadline
                    if item.get("deadline"):
                        from curator_agent.utils.date_parser import parse_deadline_date
                        app.deadline = parse_deadline_date(item["deadline"])

                    repo.create(app)
                    imported += 1
                    self.log.emit(f"Imported: {app.opportunity_name}")

                except Exception as e:
                    failed += 1
                    self.log.emit(f"Failed: {item.get('opportunity_name', 'unknown')} - {e}")

        return imported, failed

    def _import_directories(self, data: Any) -> tuple[int, int]:
        """Import directories from data."""
        if isinstance(data, dict):
            items = data.get("directories", data.get("items", []))
        else:
            items = data

        if not isinstance(items, list):
            items = [items]

        imported = 0
        failed = 0
        total = len(items)

        with session_scope() as session:
            repo = DirectoryRepository(session)

            for i, item in enumerate(items):
                try:
                    self.progress.emit(i + 1, total)

                    existing = repo.get_by_url(item.get("url", ""))
                    if existing:
                        self.log.emit(f"Skipping existing: {item.get('name')}")
                        continue

                    directory = Directory(
                        name=item.get("name", "Untitled"),
                        url=item.get("url", ""),
                        type=item.get("type"),
                        verified=item.get("verified", False),
                    )

                    repo.create(directory)
                    imported += 1
                    self.log.emit(f"Imported: {directory.name}")

                except Exception as e:
                    failed += 1
                    self.log.emit(f"Failed: {item.get('name', 'unknown')} - {e}")

        return imported, failed

    def _generate_id(self) -> str:
        """Generate a unique ID for an opportunity."""
        import hashlib
        import time

        return hashlib.sha256(str(time.time()).encode()).hexdigest()[:8]


class ImportDialog(QDialog):
    """Dialog for importing data from files."""

    import_complete = Signal(int, int)  # imported, failed

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Import Data")
        self.setMinimumSize(450, 300)
        self.selected_file: Optional[Path] = None
        self._worker: Optional[ImportWorker] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # File selection
        file_group = QWidget()
        file_layout = QHBoxLayout(file_group)
        file_layout.setContentsMargins(0, 0, 0, 0)

        self.file_label = QLabel("No file selected")
        self.file_label.setStyleSheet("color: gray;")
        file_layout.addWidget(self.file_label, 1)

        self.browse_btn = QPushButton("Browse...")
        self.browse_btn.clicked.connect(self._browse_file)
        file_layout.addWidget(self.browse_btn)

        layout.addWidget(QLabel("File:"))
        layout.addWidget(file_group)

        # Import type selection
        layout.addWidget(QLabel("Import as:"))

        self.type_opportunities = QRadioButton("Opportunities")
        self.type_opportunities.setChecked(True)
        layout.addWidget(self.type_opportunities)

        self.type_sources = QRadioButton("Verified Sources")
        layout.addWidget(self.type_sources)

        self.type_applications = QRadioButton("Applications")
        layout.addWidget(self.type_applications)

        self.type_directories = QRadioButton("Directories")
        layout.addWidget(self.type_directories)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setVisible(False)
        layout.addWidget(self.status_label)

        layout.addStretch()

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.import_btn = QPushButton("Import")
        self.import_btn.clicked.connect(self._start_import)
        self.import_btn.setEnabled(False)
        btn_layout.addWidget(self.import_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _browse_file(self) -> None:
        """Open file browser dialog."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Import File",
            "",
            "Data Files (*.json *.yaml *.yml);;JSON Files (*.json);;YAML Files (*.yaml *.yml);;All Files (*)",
        )
        if file_path:
            self.selected_file = Path(file_path)
            self.file_label.setText(self.selected_file.name)
            self.file_label.setStyleSheet("")
            self.import_btn.setEnabled(True)

    def _get_import_type(self) -> str:
        """Get the selected import type."""
        if self.type_opportunities.isChecked():
            return "opportunities"
        elif self.type_sources.isChecked():
            return "sources"
        elif self.type_applications.isChecked():
            return "applications"
        elif self.type_directories.isChecked():
            return "directories"
        return "opportunities"

    def _start_import(self) -> None:
        """Start the import operation."""
        if not self.selected_file:
            return

        # Update UI
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setVisible(True)
        self.status_label.setText("Starting import...")
        self.import_btn.setEnabled(False)
        self.browse_btn.setEnabled(False)

        # Start worker
        self._worker = ImportWorker(
            self.selected_file,
            self._get_import_type(),
        )
        self._worker.progress.connect(self._update_progress)
        self._worker.finished.connect(self._import_complete)
        self._worker.error.connect(self._import_error)
        self._worker.log.connect(self._log_message)
        self._worker.start()

    def _update_progress(self, current: int, total: int) -> None:
        """Update progress bar."""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        self.status_label.setText(f"Processing {current}/{total}...")

    def _log_message(self, message: str) -> None:
        """Handle log messages."""
        self.status_label.setText(message)

    def _import_complete(self, imported: int, failed: int) -> None:
        """Handle successful import."""
        self.import_complete.emit(imported, failed)

        QMessageBox.information(
            self,
            "Import Complete",
            f"Import finished.\n\nImported: {imported}\nSkipped/Failed: {failed}",
        )
        self.accept()

    def _import_error(self, error: str) -> None:
        """Handle import error."""
        QMessageBox.critical(self, "Import Error", f"Import failed:\n\n{error}")
        self.progress_bar.setVisible(False)
        self.status_label.setVisible(False)
        self.import_btn.setEnabled(True)
        self.browse_btn.setEnabled(True)
