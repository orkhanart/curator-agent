#!/usr/bin/env python3
"""Curator Agent - Desktop application for tracking art opportunities.

Usage:
    curator-agent              # Launch GUI
    curator-agent --migrate    # Import existing data
    curator-agent --cli        # Run in CLI mode (no GUI)
"""

import argparse
import logging
import sys
from pathlib import Path

from curator_agent.config import get_config, APP_DIR, LOG_DIR


def setup_logging(debug: bool = False) -> None:
    """Configure application logging using centralized config."""
    from curator_agent.core.logging_config import setup_logging as configure_logging

    config = get_config()
    log_config = config.logging

    # Override level if debug flag is set
    level = logging.DEBUG if debug else log_config.get_level_int()

    configure_logging(
        log_dir=config.log_dir,
        level=level,
        structured=log_config.structured,
        colored=log_config.colored,
        max_bytes=log_config.max_bytes,
        backup_count=log_config.backup_count,
        module_levels=log_config.get_module_levels(),
    )


def run_migration(data_dir: Path) -> None:
    """Run data migration."""
    from curator_agent.core.database import init_db
    from curator_agent.migration.importer import MigrationImporter

    print(f"Initializing database...")
    init_db()

    print(f"Importing data from {data_dir}...")
    importer = MigrationImporter(data_dir)
    stats = importer.import_all()

    print("\nMigration complete!")
    print("-" * 40)
    for entity, counts in stats.items():
        print(f"{entity.capitalize()}:")
        print(f"  Imported: {counts['imported']}")
        print(f"  Skipped:  {counts['skipped']}")
        print(f"  Errors:   {counts['errors']}")


def run_gui(theme: str | None = None) -> int:
    """Run the GUI application.

    Args:
        theme: Theme to apply (system, macos, aqua, dark, light)
    """
    from curator_agent.ui.app import create_app
    from curator_agent.ui.main_window import MainWindow

    app = create_app(theme=theme)

    window = MainWindow()
    window.show()

    return app.exec()


def run_cli() -> None:
    """Run in CLI mode (for background tasks)."""
    from curator_agent.core.database import init_db
    from curator_agent.scheduler.manager import start_scheduler, stop_scheduler

    print("Curator Agent - CLI Mode")
    print("Press Ctrl+C to exit")
    print()

    init_db()
    start_scheduler()

    try:
        # Keep running until interrupted
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        stop_scheduler()


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Curator Agent - Art opportunity tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--migrate",
        action="store_true",
        help="Import existing data from data/ directory",
    )

    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Path to data directory for migration",
    )

    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in CLI mode (no GUI)",
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(args.debug)

    # Handle migration
    if args.migrate:
        data_dir = args.data_dir
        if not data_dir:
            # Try to find data directory
            data_dir = Path(__file__).parent.parent / "data"

        if not data_dir.exists():
            print(f"Error: Data directory not found: {data_dir}")
            return 1

        run_migration(data_dir)
        return 0

    # Handle CLI mode
    if args.cli:
        run_cli()
        return 0

    # Run GUI
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
