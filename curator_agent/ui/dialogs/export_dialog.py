"""Export dialog for exporting data to files."""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import yaml
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Application, Directory, Opportunity, Source
from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.repositories.sources import DirectoryRepository, SourceRepository

logger = get_logger("ui.dialogs.export_dialog")


class ExportWorker(QThread):
    """Background worker for export operations."""

    progress = Signal(int, int)  # current, total
    finished = Signal(str)  # output file path
    error = Signal(str)

    def __init__(
        self,
        file_path: Path,
        export_type: str,
        export_format: str,
        include_archived: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.file_path = file_path
        self.export_type = export_type
        self.export_format = export_format
        self.include_archived = include_archived

    def run(self) -> None:
        """Run the export operation."""
        try:
            # Gather data
            if self.export_type == "opportunities":
                data = self._export_opportunities()
            elif self.export_type == "applications":
                data = self._export_applications()
            elif self.export_type == "sources":
                data = self._export_sources()
            elif self.export_type == "directories":
                data = self._export_directories()
            elif self.export_type == "full_backup":
                data = self._export_full_backup()
            else:
                self.error.emit(f"Unknown export type: {self.export_type}")
                return

            # Write to file
            self._write_file(data)
            self.finished.emit(str(self.file_path))

        except Exception as e:
            logger.exception("Export failed")
            self.error.emit(str(e))

    def _export_opportunities(self) -> list[dict[str, Any]]:
        """Export opportunities to list of dicts."""
        with session_scope() as session:
            repo = OpportunityRepository(session)

            if self.include_archived:
                opportunities = repo.get_all()
            else:
                opportunities = repo.get_all(
                    statuses=["new", "tracked", "applied"]
                )

            result = []
            total = len(opportunities)

            for i, opp in enumerate(opportunities):
                self.progress.emit(i + 1, total)
                result.append(self._opportunity_to_dict(opp))

            return result

    def _export_applications(self) -> list[dict[str, Any]]:
        """Export applications to list of dicts."""
        with session_scope() as session:
            repo = ApplicationRepository(session)
            applications = repo.get_all()

            result = []
            total = len(applications)

            for i, app in enumerate(applications):
                self.progress.emit(i + 1, total)
                result.append(self._application_to_dict(app))

            return result

    def _export_sources(self) -> list[dict[str, Any]]:
        """Export sources to list of dicts."""
        with session_scope() as session:
            repo = SourceRepository(session)
            sources = repo.get_all()

            result = []
            total = len(sources)

            for i, source in enumerate(sources):
                self.progress.emit(i + 1, total)
                result.append(self._source_to_dict(source))

            return result

    def _export_directories(self) -> list[dict[str, Any]]:
        """Export directories to list of dicts."""
        with session_scope() as session:
            repo = DirectoryRepository(session)
            directories = repo.get_all()

            result = []
            total = len(directories)

            for i, directory in enumerate(directories):
                self.progress.emit(i + 1, total)
                result.append(self._directory_to_dict(directory))

            return result

    def _export_full_backup(self) -> dict[str, Any]:
        """Export all data as a full backup."""
        return {
            "exported_at": datetime.now().isoformat(),
            "version": "1.0",
            "opportunities": self._export_opportunities(),
            "applications": self._export_applications(),
            "sources": self._export_sources(),
            "directories": self._export_directories(),
        }

    def _opportunity_to_dict(self, opp: Opportunity) -> dict[str, Any]:
        """Convert opportunity to dictionary."""
        return {
            "id": opp.id,
            "title": opp.title,
            "type": opp.type,
            "org_name": opp.org_name,
            "org_url": opp.org_url,
            "org_location": opp.org_location,
            "org_country": opp.org_country,
            "description": opp.description,
            "benefits": opp.benefits_list,
            "tags": opp.tags_list,
            "deadline": opp.deadline.isoformat() if opp.deadline else None,
            "is_rolling": opp.is_rolling,
            "relevance_score": opp.relevance_score,
            "source_url": opp.source_url,
            "status": opp.status,
            "created_at": opp.created_at.isoformat() if opp.created_at else None,
            "updated_at": opp.updated_at.isoformat() if opp.updated_at else None,
        }

    def _application_to_dict(self, app: Application) -> dict[str, Any]:
        """Convert application to dictionary."""
        return {
            "id": app.id,
            "opportunity_id": app.opportunity_id,
            "opportunity_name": app.opportunity_name,
            "organization": app.organization,
            "status": app.status,
            "deadline": app.deadline.isoformat() if app.deadline else None,
            "submitted_at": app.submitted_at.isoformat() if app.submitted_at else None,
            "notes": app.notes,
            "created_at": app.created_at.isoformat() if app.created_at else None,
            "updated_at": app.updated_at.isoformat() if app.updated_at else None,
        }

    def _source_to_dict(self, source: Source) -> dict[str, Any]:
        """Convert source to dictionary."""
        return {
            "id": source.id,
            "name": source.name,
            "url": source.url,
            "category": source.category,
            "region": source.region_list,
            "verified": source.verified,
            "last_verified": source.last_verified.isoformat() if source.last_verified else None,
        }

    def _directory_to_dict(self, directory: Directory) -> dict[str, Any]:
        """Convert directory to dictionary."""
        return {
            "id": directory.id,
            "name": directory.name,
            "url": directory.url,
            "type": directory.type,
            "verified": directory.verified,
            "last_verified": directory.last_verified.isoformat() if directory.last_verified else None,
        }

    def _write_file(self, data: Any) -> None:
        """Write data to file in specified format."""
        if self.export_format == "json":
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

        elif self.export_format == "yaml":
            with open(self.file_path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True)

        elif self.export_format == "csv":
            if isinstance(data, list) and data:
                with open(self.file_path, "w", encoding="utf-8", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=data[0].keys())
                    writer.writeheader()
                    for row in data:
                        # Flatten any nested structures for CSV
                        flat_row = {}
                        for k, v in row.items():
                            if isinstance(v, (list, dict)):
                                flat_row[k] = json.dumps(v)
                            else:
                                flat_row[k] = v
                        writer.writerow(flat_row)
            else:
                raise ValueError("CSV export requires a list of items")


class ExportDialog(QDialog):
    """Dialog for exporting data to files."""

    export_complete = Signal(str)  # file path

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export Data")
        self.setMinimumSize(400, 280)
        self._worker: Optional[ExportWorker] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # Export type
        type_group = QGroupBox("What to export")
        type_layout = QVBoxLayout(type_group)

        self.type_combo = QComboBox()
        self.type_combo.addItem("All Opportunities", "opportunities")
        self.type_combo.addItem("Tracked Applications", "applications")
        self.type_combo.addItem("Verified Sources", "sources")
        self.type_combo.addItem("Directories", "directories")
        self.type_combo.addItem("Full Backup (Everything)", "full_backup")
        type_layout.addWidget(self.type_combo)

        layout.addWidget(type_group)

        # Format
        format_group = QGroupBox("Export format")
        format_layout = QVBoxLayout(format_group)

        self.format_combo = QComboBox()
        self.format_combo.addItem("JSON", "json")
        self.format_combo.addItem("YAML", "yaml")
        self.format_combo.addItem("CSV (flat data only)", "csv")
        format_layout.addWidget(self.format_combo)

        layout.addWidget(format_group)

        # Options
        options_group = QGroupBox("Options")
        options_layout = QVBoxLayout(options_group)

        self.include_archived = QCheckBox("Include archived/dismissed items")
        options_layout.addWidget(self.include_archived)

        layout.addWidget(options_group)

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

        self.export_btn = QPushButton("Export...")
        self.export_btn.clicked.connect(self._start_export)
        btn_layout.addWidget(self.export_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _get_default_filename(self) -> str:
        """Generate default filename based on export type."""
        export_type = self.type_combo.currentData()
        export_format = self.format_combo.currentData()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        return f"curator_{export_type}_{timestamp}.{export_format}"

    def _start_export(self) -> None:
        """Start the export operation."""
        export_format = self.format_combo.currentData()

        # Get file path
        filters = {
            "json": "JSON Files (*.json)",
            "yaml": "YAML Files (*.yaml)",
            "csv": "CSV Files (*.csv)",
        }

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Data",
            self._get_default_filename(),
            f"{filters.get(export_format, 'All Files (*)')};;All Files (*)",
        )

        if not file_path:
            return

        # Ensure correct extension
        path = Path(file_path)
        if not path.suffix:
            path = path.with_suffix(f".{export_format}")

        # Update UI
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setVisible(True)
        self.status_label.setText("Exporting...")
        self.export_btn.setEnabled(False)

        # Start worker
        self._worker = ExportWorker(
            file_path=path,
            export_type=self.type_combo.currentData(),
            export_format=export_format,
            include_archived=self.include_archived.isChecked(),
        )
        self._worker.progress.connect(self._update_progress)
        self._worker.finished.connect(self._export_complete)
        self._worker.error.connect(self._export_error)
        self._worker.start()

    def _update_progress(self, current: int, total: int) -> None:
        """Update progress bar."""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        self.status_label.setText(f"Exporting {current}/{total}...")

    def _export_complete(self, file_path: str) -> None:
        """Handle successful export."""
        self.export_complete.emit(file_path)

        QMessageBox.information(
            self,
            "Export Complete",
            f"Data exported successfully to:\n\n{file_path}",
        )
        self.accept()

    def _export_error(self, error: str) -> None:
        """Handle export error."""
        QMessageBox.critical(self, "Export Error", f"Export failed:\n\n{error}")
        self.progress_bar.setVisible(False)
        self.status_label.setVisible(False)
        self.export_btn.setEnabled(True)
