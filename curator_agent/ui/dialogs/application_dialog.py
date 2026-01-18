"""Application dialog for adding and editing applications."""

from datetime import datetime
from typing import Optional

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from curator_agent.core.database import session_scope
from curator_agent.core.logging_config import get_logger
from curator_agent.core.models import Application, Opportunity
from curator_agent.core.repositories.applications import ApplicationRepository
from curator_agent.core.repositories.opportunities import OpportunityRepository

logger = get_logger("ui.dialogs.application_dialog")


# Status workflow
STATUS_WORKFLOW = [
    ("researching", "Researching"),
    ("preparing", "Preparing"),
    ("submitted", "Submitted"),
    ("waiting", "Waiting"),
    ("accepted", "Accepted"),
    ("rejected", "Rejected"),
    ("waitlisted", "Waitlisted"),
]


class ApplicationDialog(QDialog):
    """Dialog for adding or editing an application."""

    application_saved = Signal(int)  # Emits application ID

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        application_id: Optional[int] = None,
        opportunity_id: Optional[str] = None,
    ) -> None:
        super().__init__(parent)
        self.application_id = application_id
        self.opportunity_id = opportunity_id
        self._application: Optional[Application] = None

        if application_id:
            self.setWindowTitle("Edit Application")
        else:
            self.setWindowTitle("New Application")

        self.setMinimumSize(500, 500)
        self._setup_ui()
        self._load_data()

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # Opportunity info
        opp_group = QGroupBox("Opportunity")
        opp_layout = QFormLayout(opp_group)

        self.opportunity_name = QLineEdit()
        self.opportunity_name.setPlaceholderText("Enter opportunity name...")
        opp_layout.addRow("Name:", self.opportunity_name)

        self.organization = QLineEdit()
        self.organization.setPlaceholderText("Organization name...")
        opp_layout.addRow("Organization:", self.organization)

        self.portal_url = QLineEdit()
        self.portal_url.setPlaceholderText("https://...")
        opp_layout.addRow("Portal URL:", self.portal_url)

        layout.addWidget(opp_group)

        # Status and dates
        status_group = QGroupBox("Status & Dates")
        status_layout = QFormLayout(status_group)

        self.status_combo = QComboBox()
        for status_value, status_label in STATUS_WORKFLOW:
            self.status_combo.addItem(status_label, status_value)
        self.status_combo.currentIndexChanged.connect(self._on_status_changed)
        status_layout.addRow("Status:", self.status_combo)

        # Deadline
        deadline_layout = QHBoxLayout()
        self.deadline_edit = QDateEdit()
        self.deadline_edit.setCalendarPopup(True)
        self.deadline_edit.setDate(QDate.currentDate().addDays(30))
        deadline_layout.addWidget(self.deadline_edit)

        self.deadline_clear_btn = QPushButton("Clear")
        self.deadline_clear_btn.clicked.connect(self._clear_deadline)
        deadline_layout.addWidget(self.deadline_clear_btn)
        deadline_layout.addStretch()

        status_layout.addRow("Deadline:", deadline_layout)

        # Submitted date
        submitted_layout = QHBoxLayout()
        self.submitted_edit = QDateEdit()
        self.submitted_edit.setCalendarPopup(True)
        self.submitted_edit.setDate(QDate.currentDate())
        self.submitted_edit.setEnabled(False)
        submitted_layout.addWidget(self.submitted_edit)

        self.submitted_clear_btn = QPushButton("Clear")
        self.submitted_clear_btn.clicked.connect(self._clear_submitted)
        self.submitted_clear_btn.setEnabled(False)
        submitted_layout.addWidget(self.submitted_clear_btn)
        submitted_layout.addStretch()

        status_layout.addRow("Submitted:", submitted_layout)

        # Notification date
        notification_layout = QHBoxLayout()
        self.notification_edit = QDateEdit()
        self.notification_edit.setCalendarPopup(True)
        self.notification_edit.setDate(QDate.currentDate().addMonths(2))
        notification_layout.addWidget(self.notification_edit)

        self.notification_clear_btn = QPushButton("Clear")
        self.notification_clear_btn.clicked.connect(self._clear_notification)
        notification_layout.addWidget(self.notification_clear_btn)
        notification_layout.addStretch()

        status_layout.addRow("Notification:", notification_layout)

        layout.addWidget(status_group)

        # Confirmation
        confirm_group = QGroupBox("Confirmation")
        confirm_layout = QFormLayout(confirm_group)

        self.confirmation_number = QLineEdit()
        self.confirmation_number.setPlaceholderText("Confirmation/reference number...")
        confirm_layout.addRow("Confirmation #:", self.confirmation_number)

        layout.addWidget(confirm_group)

        # Notes
        notes_group = QGroupBox("Notes")
        notes_layout = QVBoxLayout(notes_group)

        self.notes = QTextEdit()
        self.notes.setPlaceholderText("Add notes about this application...")
        self.notes.setMaximumHeight(120)
        notes_layout.addWidget(self.notes)

        layout.addWidget(notes_group)

        # Buttons
        btn_layout = QHBoxLayout()

        if self.application_id:
            self.delete_btn = QPushButton("Delete")
            self.delete_btn.setStyleSheet("color: red;")
            self.delete_btn.clicked.connect(self._delete_application)
            btn_layout.addWidget(self.delete_btn)

        btn_layout.addStretch()

        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self._save_application)
        self.save_btn.setDefault(True)
        btn_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)

        layout.addLayout(btn_layout)

    def _load_data(self) -> None:
        """Load existing data if editing."""
        # Load from linked opportunity if provided
        if self.opportunity_id:
            with session_scope() as session:
                repo = OpportunityRepository(session)
                opp = repo.get_by_id(self.opportunity_id)
                if opp:
                    self.opportunity_name.setText(opp.title)
                    self.organization.setText(opp.org_name or "")
                    if opp.deadline:
                        self.deadline_edit.setDate(QDate(
                            opp.deadline.year,
                            opp.deadline.month,
                            opp.deadline.day,
                        ))

        # Load existing application if editing
        if self.application_id:
            with session_scope() as session:
                repo = ApplicationRepository(session)
                app = repo.get_by_id(self.application_id)
                if app:
                    self._application = app

                    self.opportunity_name.setText(app.opportunity_name or "")
                    self.organization.setText(app.organization or "")
                    self.portal_url.setText(app.portal_url or "")

                    # Set status
                    for i in range(self.status_combo.count()):
                        if self.status_combo.itemData(i) == app.status:
                            self.status_combo.setCurrentIndex(i)
                            break

                    # Set dates
                    if app.deadline:
                        self.deadline_edit.setDate(QDate(
                            app.deadline.year,
                            app.deadline.month,
                            app.deadline.day,
                        ))

                    if app.submitted_date:
                        self.submitted_edit.setDate(QDate(
                            app.submitted_date.year,
                            app.submitted_date.month,
                            app.submitted_date.day,
                        ))
                        self.submitted_edit.setEnabled(True)
                        self.submitted_clear_btn.setEnabled(True)

                    if app.notification_date:
                        self.notification_edit.setDate(QDate(
                            app.notification_date.year,
                            app.notification_date.month,
                            app.notification_date.day,
                        ))

                    self.confirmation_number.setText(app.confirmation_number or "")
                    self.notes.setText(app.notes or "")

    def _on_status_changed(self, index: int) -> None:
        """Handle status change."""
        status = self.status_combo.itemData(index)

        # Enable submitted date for submitted+ statuses
        submitted_statuses = ["submitted", "waiting", "accepted", "rejected", "waitlisted"]
        enable_submitted = status in submitted_statuses

        self.submitted_edit.setEnabled(enable_submitted)
        self.submitted_clear_btn.setEnabled(enable_submitted)

        # Auto-set submitted date when moving to submitted
        if status == "submitted" and not self._application:
            self.submitted_edit.setDate(QDate.currentDate())

    def _clear_deadline(self) -> None:
        """Clear the deadline date."""
        self.deadline_edit.setDate(QDate.currentDate().addDays(30))

    def _clear_submitted(self) -> None:
        """Clear the submitted date."""
        self.submitted_edit.setDate(QDate.currentDate())

    def _clear_notification(self) -> None:
        """Clear the notification date."""
        self.notification_edit.setDate(QDate.currentDate().addMonths(2))

    def _save_application(self) -> None:
        """Save the application."""
        # Validate
        if not self.opportunity_name.text().strip():
            QMessageBox.warning(self, "Validation Error", "Opportunity name is required.")
            return

        try:
            with session_scope() as session:
                repo = ApplicationRepository(session)

                if self.application_id:
                    app = repo.get_by_id(self.application_id)
                    if not app:
                        QMessageBox.critical(self, "Error", "Application not found.")
                        return
                else:
                    app = Application()

                # Set fields
                app.opportunity_id = self.opportunity_id
                app.opportunity_name = self.opportunity_name.text().strip()
                app.organization = self.organization.text().strip() or None
                app.portal_url = self.portal_url.text().strip() or None
                app.status = self.status_combo.currentData()

                # Set dates
                deadline_date = self.deadline_edit.date()
                app.deadline = datetime(
                    deadline_date.year(),
                    deadline_date.month(),
                    deadline_date.day(),
                )

                if self.submitted_edit.isEnabled():
                    submitted_date = self.submitted_edit.date()
                    app.submitted_date = datetime(
                        submitted_date.year(),
                        submitted_date.month(),
                        submitted_date.day(),
                    )

                notification_date = self.notification_edit.date()
                app.notification_date = datetime(
                    notification_date.year(),
                    notification_date.month(),
                    notification_date.day(),
                )

                app.confirmation_number = self.confirmation_number.text().strip() or None
                app.notes = self.notes.toPlainText().strip() or None

                if self.application_id:
                    repo.update(app)
                else:
                    repo.create(app)

                app_id = app.id

            self.application_saved.emit(app_id)
            self.accept()

        except Exception as e:
            logger.exception("Failed to save application")
            QMessageBox.critical(self, "Error", f"Failed to save application:\n\n{e}")

    def _delete_application(self) -> None:
        """Delete the application."""
        reply = QMessageBox.question(
            self,
            "Delete Application",
            "Are you sure you want to delete this application?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                with session_scope() as session:
                    repo = ApplicationRepository(session)
                    repo.delete(self.application_id)

                self.accept()

            except Exception as e:
                logger.exception("Failed to delete application")
                QMessageBox.critical(self, "Error", f"Failed to delete application:\n\n{e}")


class StatusChangeDialog(QDialog):
    """Quick dialog for changing application status."""

    status_changed = Signal(int, str)  # app_id, new_status

    def __init__(
        self,
        application_id: int,
        current_status: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.application_id = application_id
        self.current_status = current_status
        self.setWindowTitle("Change Status")
        self.setMinimumWidth(300)
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)

        # Current status
        current_label = QLabel(f"Current status: {self.current_status.capitalize()}")
        current_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(current_label)

        layout.addWidget(QLabel("Move to:"))

        # Status buttons
        for status_value, status_label in STATUS_WORKFLOW:
            if status_value != self.current_status:
                btn = QPushButton(status_label)
                btn.clicked.connect(lambda checked, s=status_value: self._change_status(s))
                layout.addWidget(btn)

        layout.addStretch()

        # Cancel
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        layout.addWidget(cancel_btn)

    def _change_status(self, new_status: str) -> None:
        """Change the application status."""
        try:
            with session_scope() as session:
                repo = ApplicationRepository(session)
                app = repo.get_by_id(self.application_id)
                if app:
                    app.status = new_status

                    # Auto-set submitted date when moving to submitted
                    if new_status == "submitted" and not app.submitted_date:
                        app.submitted_date = datetime.now()

                    repo.update(app)

            self.status_changed.emit(self.application_id, new_status)
            self.accept()

        except Exception as e:
            logger.exception("Failed to change status")
            QMessageBox.critical(self, "Error", f"Failed to change status:\n\n{e}")
