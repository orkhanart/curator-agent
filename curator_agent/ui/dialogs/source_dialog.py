"""Source dialogs for adding verified sources and directories."""

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Directory, Source
from curator_agent.core.repositories.sources import DirectoryRepository, SourceRepository

logger = get_logger("ui.dialogs.source_dialog")


# Source categories from verified_sources.yaml patterns
SOURCE_CATEGORIES = [
    "Festival",
    "Museum",
    "Gallery",
    "Art Center",
    "Residency",
    "Award",
    "Grant Foundation",
    "Biennale",
    "Art Fair",
    "University",
    "Research Center",
    "Other",
]

# Regions
REGIONS = [
    "USA",
    "UK",
    "Germany",
    "France",
    "Netherlands",
    "Austria",
    "Switzerland",
    "Italy",
    "Spain",
    "Japan",
    "South Korea",
    "China",
    "UAE",
    "Qatar",
    "Saudi Arabia",
    "Australia",
    "Canada",
    "Brazil",
    "Mexico",
    "Other",
]


class AddSourceDialog(QDialog):
    """Dialog for adding a verified source."""

    source_added = Signal(int)  # Emits source ID

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        url: Optional[str] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Verified Source")
        self.setMinimumSize(450, 350)
        self._initial_url = url
        self._setup_ui()

        if url:
            self.url_input.setText(url)

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # Basic info
        info_group = QGroupBox("Source Information")
        info_layout = QFormLayout(info_group)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Ars Electronica")
        info_layout.addRow("Name:", self.name_input)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://...")
        info_layout.addRow("URL:", self.url_input)

        layout.addWidget(info_group)

        # Classification
        class_group = QGroupBox("Classification")
        class_layout = QFormLayout(class_group)

        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        for cat in SOURCE_CATEGORIES:
            self.category_combo.addItem(cat)
        class_layout.addRow("Category:", self.category_combo)

        # Region (multi-select via checkboxes)
        class_layout.addRow(QLabel("Regions:"), QWidget())

        region_widget = QWidget()
        region_layout = QVBoxLayout(region_widget)
        region_layout.setContentsMargins(0, 0, 0, 0)

        self.region_checkboxes: dict[str, QCheckBox] = {}
        row_layout = None
        for i, region in enumerate(REGIONS):
            if i % 4 == 0:
                row_layout = QHBoxLayout()
                region_layout.addLayout(row_layout)

            cb = QCheckBox(region)
            self.region_checkboxes[region] = cb
            if row_layout:
                row_layout.addWidget(cb)

        if row_layout:
            row_layout.addStretch()

        class_layout.addRow("", region_widget)

        layout.addWidget(class_group)

        # Verification
        verify_group = QGroupBox("Verification")
        verify_layout = QVBoxLayout(verify_group)

        self.verified_cb = QCheckBox("Mark as verified")
        self.verified_cb.setChecked(True)
        verify_layout.addWidget(self.verified_cb)

        self.verify_btn = QPushButton("Verify URL Now")
        self.verify_btn.clicked.connect(self._verify_url)
        verify_layout.addWidget(self.verify_btn)

        self.verify_status = QLabel("")
        verify_layout.addWidget(self.verify_status)

        layout.addWidget(verify_group)

        layout.addStretch()

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.save_btn = QPushButton("Add Source")
        self.save_btn.clicked.connect(self._save_source)
        self.save_btn.setDefault(True)
        btn_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _verify_url(self) -> None:
        """Verify the URL is accessible."""
        url = self.url_input.text().strip()
        if not url:
            self.verify_status.setText("Please enter a URL first.")
            return

        self.verify_status.setText("Checking...")
        self.verify_btn.setEnabled(False)

        try:
            import requests

            response = requests.head(url, timeout=10, allow_redirects=True)
            if response.status_code < 400:
                self.verify_status.setText(f"URL is accessible (status: {response.status_code})")
                self.verify_status.setStyleSheet("color: green;")
            else:
                self.verify_status.setText(f"URL returned error: {response.status_code}")
                self.verify_status.setStyleSheet("color: orange;")

        except Exception as e:
            self.verify_status.setText(f"Verification failed: {e}")
            self.verify_status.setStyleSheet("color: red;")

        finally:
            self.verify_btn.setEnabled(True)

    def _save_source(self) -> None:
        """Save the new source."""
        name = self.name_input.text().strip()
        url = self.url_input.text().strip()

        if not name:
            QMessageBox.warning(self, "Validation Error", "Name is required.")
            return

        if not url:
            QMessageBox.warning(self, "Validation Error", "URL is required.")
            return

        # Get selected regions
        regions = [r for r, cb in self.region_checkboxes.items() if cb.isChecked()]

        try:
            with session_scope() as session:
                repo = SourceRepository(session)

                # Check for existing
                existing = repo.get_by_url(url)
                if existing:
                    QMessageBox.warning(
                        self,
                        "Duplicate Source",
                        f"A source with this URL already exists: {existing.name}",
                    )
                    return

                source = Source(
                    name=name,
                    url=url,
                    category=self.category_combo.currentText(),
                    verified=self.verified_cb.isChecked(),
                )
                source.region_list = regions

                if self.verified_cb.isChecked():
                    from datetime import datetime
                    source.last_verified = datetime.now()

                repo.create(source)
                source_id = source.id

            self.source_added.emit(source_id)
            self.accept()

        except Exception as e:
            logger.exception("Failed to save source")
            QMessageBox.critical(self, "Error", f"Failed to save source:\n\n{e}")


# Directory types from directories.yaml patterns
DIRECTORY_TYPES = [
    "Residency Database",
    "Opportunity Aggregator",
    "Open Call Platform",
    "Festival Directory",
    "Grant Database",
    "Art Resource",
    "Other",
]


class AddDirectoryDialog(QDialog):
    """Dialog for adding a directory/aggregator site."""

    directory_added = Signal(int)  # Emits directory ID

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        url: Optional[str] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add Directory")
        self.setMinimumSize(400, 280)
        self._initial_url = url
        self._setup_ui()

        if url:
            self.url_input.setText(url)

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # Basic info
        info_group = QGroupBox("Directory Information")
        info_layout = QFormLayout(info_group)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., TransArtists")
        info_layout.addRow("Name:", self.name_input)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://...")
        info_layout.addRow("URL:", self.url_input)

        layout.addWidget(info_group)

        # Classification
        class_group = QGroupBox("Type")
        class_layout = QFormLayout(class_group)

        self.type_combo = QComboBox()
        self.type_combo.setEditable(True)
        for dtype in DIRECTORY_TYPES:
            self.type_combo.addItem(dtype)
        class_layout.addRow("Type:", self.type_combo)

        self.frequency_combo = QComboBox()
        self.frequency_combo.addItems(["Weekly", "Bi-weekly", "Monthly", "As needed"])
        class_layout.addRow("Check Frequency:", self.frequency_combo)

        layout.addWidget(class_group)

        # Verification
        self.verified_cb = QCheckBox("Mark as verified")
        self.verified_cb.setChecked(True)
        layout.addWidget(self.verified_cb)

        layout.addStretch()

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.save_btn = QPushButton("Add Directory")
        self.save_btn.clicked.connect(self._save_directory)
        self.save_btn.setDefault(True)
        btn_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _save_directory(self) -> None:
        """Save the new directory."""
        name = self.name_input.text().strip()
        url = self.url_input.text().strip()

        if not name:
            QMessageBox.warning(self, "Validation Error", "Name is required.")
            return

        if not url:
            QMessageBox.warning(self, "Validation Error", "URL is required.")
            return

        try:
            with session_scope() as session:
                repo = DirectoryRepository(session)

                # Check for existing
                existing = repo.get_by_url(url)
                if existing:
                    QMessageBox.warning(
                        self,
                        "Duplicate Directory",
                        f"A directory with this URL already exists: {existing.name}",
                    )
                    return

                directory = Directory(
                    name=name,
                    url=url,
                    type=self.type_combo.currentText(),
                    check_frequency=self.frequency_combo.currentText(),
                    verified=self.verified_cb.isChecked(),
                )

                repo.create(directory)
                directory_id = directory.id

            self.directory_added.emit(directory_id)
            self.accept()

        except Exception as e:
            logger.exception("Failed to save directory")
            QMessageBox.critical(self, "Error", f"Failed to save directory:\n\n{e}")
