"""Background job scheduler using APScheduler."""

import logging
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from apscheduler.events import (
    EVENT_JOB_EXECUTED,
    EVENT_JOB_ERROR,
    JobExecutionEvent,
)
from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from PySide6.QtCore import QObject, Signal

from curator_agent.config import get_config, DB_PATH
from curator_agent.core.exceptions import SchedulerError


logger = logging.getLogger(__name__)


class JobSignals(QObject):
    """Qt signals for job completion events.

    These signals are emitted when background jobs complete, allowing
    the UI to respond appropriately without hardcoded timers.
    """

    # Emitted when any job completes successfully (job_id, result)
    job_completed = Signal(str, object)

    # Emitted when any job fails (job_id, error_message)
    job_failed = Signal(str, str)

    # Specific signals for common jobs
    sync_completed = Signal(bool, str)  # (success, message)
    verification_completed = Signal(int, int)  # (verified, failed)
    research_completed = Signal(str, int)  # (category, found_count)


class SchedulerManager:
    """Manages background job scheduling."""

    def __init__(self):
        self.config = get_config()

        # Qt signals for job completion
        self.signals = JobSignals()

        # Use separate database for scheduler to avoid locking main DB
        scheduler_db = Path(DB_PATH).parent / "scheduler.db"

        # Configure job stores
        jobstores = {
            "default": SQLAlchemyJobStore(
                url=f"sqlite:///{scheduler_db}",
                engine_options={"connect_args": {"timeout": 30}}
            )
        }

        # Configure executors
        executors = {
            "default": ThreadPoolExecutor(max_workers=3)
        }

        # Job defaults
        job_defaults = {
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 3600,  # 1 hour
        }

        self.scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
        )

        # Add event listeners for job completion
        self.scheduler.add_listener(
            self._on_job_executed,
            EVENT_JOB_EXECUTED | EVENT_JOB_ERROR,
        )

        self._jobs_registered = False

    def _on_job_executed(self, event: JobExecutionEvent) -> None:
        """Handle job execution events and emit appropriate signals."""
        job_id = event.job_id

        if event.exception:
            # Job failed
            error_msg = str(event.exception)
            logger.error("Job %s failed: %s", job_id, error_msg)
            self.signals.job_failed.emit(job_id, error_msg)

            # Emit specific failure signals
            if job_id == "notion_sync":
                self.signals.sync_completed.emit(False, error_msg)
        else:
            # Job succeeded
            logger.info("Job %s completed successfully", job_id)
            self.signals.job_completed.emit(job_id, event.retval)

            # Emit specific success signals based on job type
            if job_id == "notion_sync":
                self.signals.sync_completed.emit(True, "Sync completed successfully")
            elif job_id == "url_verification":
                # Extract stats from return value if available
                result = event.retval or {}
                verified = result.get("verified", 0) if isinstance(result, dict) else 0
                failed = result.get("failed", 0) if isinstance(result, dict) else 0
                self.signals.verification_completed.emit(verified, failed)

    def start(self) -> None:
        """Start the scheduler."""
        if not self._jobs_registered:
            self._register_jobs()
            self._jobs_registered = True

        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Scheduler started")

    def stop(self) -> None:
        """Stop the scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")

    def _register_jobs(self) -> None:
        """Register all scheduled jobs."""
        from curator_agent.scheduler.jobs.deadline_alerts import run_deadline_alerts
        from curator_agent.scheduler.jobs.notion_sync import run_notion_sync
        from curator_agent.scheduler.jobs.url_verification import run_url_verification
        from curator_agent.scheduler.jobs.research_sweep import run_research_sweep

        config = self.config.scheduler

        # Deadline alerts - every N hours
        self.scheduler.add_job(
            run_deadline_alerts,
            "interval",
            hours=config.deadline_alerts_interval_hours,
            id="deadline_alerts",
            name="Check deadline alerts",
            replace_existing=True,
        )

        # Notion sync - every N hours
        self.scheduler.add_job(
            run_notion_sync,
            "interval",
            hours=config.notion_sync_interval_hours,
            id="notion_sync",
            name="Sync with Notion",
            replace_existing=True,
        )

        # URL verification - daily at specified hour
        self.scheduler.add_job(
            run_url_verification,
            "cron",
            hour=config.url_verification_hour,
            id="url_verification",
            name="Verify URLs",
            replace_existing=True,
        )

        # Weekly research sweep - specified day and hour
        self.scheduler.add_job(
            run_research_sweep,
            "cron",
            day_of_week=config.weekly_research_day,
            hour=config.weekly_research_hour,
            id="weekly_research",
            name="Weekly research sweep",
            replace_existing=True,
        )

        logger.info("Registered %d jobs", len(self.scheduler.get_jobs()))

    def get_jobs(self) -> list[dict]:
        """Get list of scheduled jobs."""
        jobs = []
        for job in self.scheduler.get_jobs():
            # next_run_time may be None if scheduler not started yet
            next_run = getattr(job, 'next_run_time', None)
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": next_run.isoformat() if next_run else None,
                "trigger": str(job.trigger),
            })
        return jobs

    def run_job_now(self, job_id: str) -> bool:
        """Run a job immediately.

        Args:
            job_id: ID of the job to run

        Returns:
            True if job was triggered, False if not found
        """
        job = self.scheduler.get_job(job_id)
        if job:
            job.modify(next_run_time=datetime.now())
            return True
        return False

    def pause_job(self, job_id: str) -> bool:
        """Pause a scheduled job.

        Args:
            job_id: ID of the job to pause

        Returns:
            True if job was paused, False if not found

        Raises:
            SchedulerError: If an unexpected error occurs
        """
        try:
            self.scheduler.pause_job(job_id)
            logger.info("Paused job: %s", job_id)
            return True
        except JobLookupError:
            logger.warning("Job not found for pause: %s", job_id)
            return False
        except (RuntimeError, ValueError) as e:
            logger.error("Failed to pause job %s: %s", job_id, e)
            raise SchedulerError(
                f"Failed to pause job: {e}",
                job_id=job_id,
            ) from e

    def resume_job(self, job_id: str) -> bool:
        """Resume a paused job.

        Args:
            job_id: ID of the job to resume

        Returns:
            True if job was resumed, False if not found

        Raises:
            SchedulerError: If an unexpected error occurs
        """
        try:
            self.scheduler.resume_job(job_id)
            logger.info("Resumed job: %s", job_id)
            return True
        except JobLookupError:
            logger.warning("Job not found for resume: %s", job_id)
            return False
        except (RuntimeError, ValueError) as e:
            logger.error("Failed to resume job %s: %s", job_id, e)
            raise SchedulerError(
                f"Failed to resume job: {e}",
                job_id=job_id,
            ) from e

    def add_one_time_job(
        self,
        func: Callable,
        job_id: str,
        run_at: Optional[datetime] = None,
        **kwargs,
    ) -> None:
        """Add a one-time job.

        Args:
            func: Function to run
            job_id: Unique job ID
            run_at: When to run (default: now)
            **kwargs: Arguments to pass to function
        """
        if run_at is None:
            run_at = datetime.now()

        self.scheduler.add_job(
            func,
            "date",
            run_date=run_at,
            id=job_id,
            kwargs=kwargs,
            replace_existing=True,
        )


# Global scheduler instance
_scheduler: Optional[SchedulerManager] = None


def get_scheduler() -> SchedulerManager:
    """Get or create the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = SchedulerManager()
    return _scheduler


def start_scheduler() -> None:
    """Start the global scheduler."""
    scheduler = get_scheduler()
    scheduler.start()


def stop_scheduler() -> None:
    """Stop the global scheduler."""
    global _scheduler
    if _scheduler:
        _scheduler.stop()
        _scheduler = None
