# PRD-007: Testing Infrastructure

## Overview
Create comprehensive testing infrastructure with unit tests, integration tests, and UI tests.

## Problem Statement
1. Zero test files exist despite pytest in requirements
2. No test coverage for critical business logic
3. Regressions go undetected
4. No CI/CD pipeline configuration
5. Cannot safely refactor code

## Goals
1. Achieve 80%+ code coverage on core modules
2. Add unit tests for all business logic
3. Add integration tests for database and API operations
4. Add UI tests using pytest-qt
5. Configure CI pipeline

## Technical Requirements

### 1. Test Directory Structure

```
tests/
├── __init__.py
├── conftest.py                    # Shared fixtures
├── unit/
│   ├── __init__.py
│   ├── test_deduplication.py
│   ├── test_relevance.py
│   ├── test_date_parser.py
│   ├── test_url_normalizer.py
│   ├── test_validators.py
│   └── test_exceptions.py
├── integration/
│   ├── __init__.py
│   ├── test_database.py
│   ├── test_repositories.py
│   ├── test_notion_sync.py
│   └── test_research_engine.py
├── ui/
│   ├── __init__.py
│   ├── test_main_window.py
│   └── test_dialogs.py
└── fixtures/
    ├── opportunities.json
    ├── sources.yaml
    └── mock_responses/
        ├── notion_response.json
        └── webpage.html
```

### 2. Shared Fixtures (conftest.py)

```python
"""Shared test fixtures."""

import pytest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import Mock, AsyncMock

from curator_agent.core.models import Base
from curator_agent.core.database import init_db
from curator_agent.config import Settings

@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Create test settings with temp directories."""
    return Settings(
        data_dir=tmp_path / "data",
        log_dir=tmp_path / "logs",
        max_concurrent_requests=2,
        requests_per_minute=10
    )

@pytest.fixture
def db_session(tmp_path: Path):
    """Create in-memory database session."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    yield session

    session.close()
    engine.dispose()

@pytest.fixture
def sample_opportunity() -> dict:
    """Sample opportunity data."""
    return {
        "title": "AI Art Residency 2026",
        "organization": "Digital Arts Lab",
        "type": "residency",
        "deadline": "2026-03-15",
        "source_url": "https://example.com/residency",
        "description": "A residency for AI and generative artists",
        "relevance_score": 0.85
    }

@pytest.fixture
def mock_httpx_client():
    """Mock HTTP client for web requests."""
    client = AsyncMock()
    client.get.return_value = Mock(
        status_code=200,
        text="<html><body>Test page</body></html>",
        headers={"content-type": "text/html"}
    )
    return client

@pytest.fixture
def mock_notion_client():
    """Mock Notion client."""
    client = Mock()
    client.databases.query.return_value = {
        "results": [],
        "has_more": False
    }
    return client

# Fixtures directory path
@pytest.fixture
def fixtures_path() -> Path:
    return Path(__file__).parent / "fixtures"
```

### 3. Unit Tests

#### test_deduplication.py
```python
"""Tests for deduplication service."""

import pytest
from curator_agent.core.services.deduplication import (
    DeduplicationService,
    normalize_text,
    calculate_similarity
)
from curator_agent.core.models import Opportunity

class TestNormalizeText:
    def test_lowercase(self):
        assert normalize_text("Hello World") == "hello world"

    def test_removes_extra_spaces(self):
        assert normalize_text("hello   world") == "hello world"

    def test_removes_punctuation(self):
        assert normalize_text("hello, world!") == "hello world"

    def test_empty_string(self):
        assert normalize_text("") == ""

    def test_none_input(self):
        assert normalize_text(None) == ""

class TestCalculateSimilarity:
    def test_identical_strings(self):
        assert calculate_similarity("hello", "hello") == 1.0

    def test_completely_different(self):
        assert calculate_similarity("abc", "xyz") < 0.5

    def test_partial_match(self):
        score = calculate_similarity(
            "AI Art Residency Berlin",
            "AI Art Residency in Berlin 2026"
        )
        assert 0.7 < score < 1.0

class TestDeduplicationService:
    def test_finds_exact_duplicate(self, db_session, sample_opportunity):
        service = DeduplicationService(db_session)

        # Create existing opportunity
        existing = Opportunity(**sample_opportunity)
        db_session.add(existing)
        db_session.commit()

        # Check for duplicate
        new_opp = Opportunity(**sample_opportunity)
        duplicates = service.find_duplicates(new_opp)

        assert len(duplicates) == 1
        assert duplicates[0].id == existing.id

    def test_finds_similar_title(self, db_session, sample_opportunity):
        service = DeduplicationService(db_session)

        existing = Opportunity(**sample_opportunity)
        db_session.add(existing)
        db_session.commit()

        # Slightly different title
        sample_opportunity["title"] = "AI Art Residency Program 2026"
        sample_opportunity["source_url"] = "https://different.com"
        new_opp = Opportunity(**sample_opportunity)

        duplicates = service.find_duplicates(new_opp)
        assert len(duplicates) == 1

    def test_no_false_positives(self, db_session, sample_opportunity):
        service = DeduplicationService(db_session)

        existing = Opportunity(**sample_opportunity)
        db_session.add(existing)
        db_session.commit()

        # Completely different opportunity
        new_opp = Opportunity(
            title="Traditional Painting Workshop",
            organization="Art School",
            type="workshop",
            source_url="https://other.com/workshop"
        )

        duplicates = service.find_duplicates(new_opp)
        assert len(duplicates) == 0
```

#### test_relevance.py
```python
"""Tests for relevance scoring."""

import pytest
from curator_agent.core.services.relevance import (
    RelevanceEngine,
    calculate_keyword_score,
    calculate_type_score
)

class TestRelevanceEngine:
    @pytest.fixture
    def engine(self):
        return RelevanceEngine()

    def test_high_relevance_ai_art(self, engine):
        score = engine.calculate_score({
            "title": "AI Art Residency",
            "description": "For artists working with machine learning and generative systems",
            "type": "residency",
            "tags": ["AI", "generative", "new media"]
        })
        assert score >= 0.7

    def test_medium_relevance_contemporary(self, engine):
        score = engine.calculate_score({
            "title": "Contemporary Art Fellowship",
            "description": "For emerging contemporary artists",
            "type": "fellowship",
            "tags": ["contemporary"]
        })
        assert 0.4 <= score < 0.7

    def test_low_relevance_traditional(self, engine):
        score = engine.calculate_score({
            "title": "Oil Painting Workshop",
            "description": "Learn traditional oil painting techniques",
            "type": "workshop",
            "tags": ["painting", "traditional"]
        })
        assert score < 0.4

    def test_score_bounds(self, engine):
        score = engine.calculate_score({
            "title": "Test",
            "description": "",
            "type": "other"
        })
        assert 0.0 <= score <= 1.0
```

#### test_date_parser.py
```python
"""Tests for date parsing utilities."""

import pytest
from datetime import datetime, date
from curator_agent.utils.date_parser import (
    parse_deadline,
    validate_parsed_date,
    extract_dates_from_text
)

class TestParseDeadline:
    def test_iso_format(self):
        result = parse_deadline("2026-03-15")
        assert result.date() == date(2026, 3, 15)

    def test_us_format(self):
        result = parse_deadline("March 15, 2026")
        assert result.date() == date(2026, 3, 15)

    def test_european_format(self):
        result = parse_deadline("15 March 2026")
        assert result.date() == date(2026, 3, 15)

    def test_with_context(self):
        result = parse_deadline("Deadline: March 15, 2026")
        assert result.date() == date(2026, 3, 15)

    def test_invalid_returns_none(self):
        result = parse_deadline("no date here")
        assert result is None

    def test_duration_not_misinterpreted(self):
        # "2-3 days" should NOT be parsed as Feb 3
        result = parse_deadline("Response within 2-3 days", strict=True)
        assert result is None

class TestValidateParsedDate:
    def test_valid_future_date(self):
        future = datetime.now().replace(year=datetime.now().year + 1)
        is_valid, error = validate_parsed_date(future)
        assert is_valid is True
        assert error is None

    def test_too_far_past(self):
        past = datetime(2020, 1, 1)
        is_valid, error = validate_parsed_date(past)
        assert is_valid is False
        assert "past" in error.lower()

    def test_too_far_future(self):
        far_future = datetime(2050, 1, 1)
        is_valid, error = validate_parsed_date(far_future)
        assert is_valid is False
        assert "future" in error.lower()
```

#### test_url_normalizer.py
```python
"""Tests for URL normalization."""

import pytest
from curator_agent.utils.url_normalizer import (
    normalize_url,
    ensure_scheme,
    extract_domain
)

class TestNormalizeUrl:
    def test_removes_tracking_params(self):
        url = "https://example.com/page?utm_source=test&id=123"
        result = normalize_url(url)
        assert "utm_source" not in result
        assert "id=123" in result

    def test_lowercase_domain(self):
        url = "https://EXAMPLE.COM/Page"
        result = normalize_url(url)
        assert "example.com" in result

    def test_removes_trailing_slash(self):
        url = "https://example.com/page/"
        result = normalize_url(url)
        assert not result.endswith("/")

    def test_preserves_path(self):
        url = "https://example.com/path/to/page"
        result = normalize_url(url)
        assert "/path/to/page" in result

class TestEnsureScheme:
    def test_adds_https(self):
        assert ensure_scheme("example.com") == "https://example.com"

    def test_preserves_http(self):
        assert ensure_scheme("http://example.com") == "http://example.com"

    def test_preserves_https(self):
        assert ensure_scheme("https://example.com") == "https://example.com"
```

### 4. Integration Tests

#### test_repositories.py
```python
"""Integration tests for repositories."""

import pytest
from curator_agent.core.repositories.opportunities import OpportunityRepository
from curator_agent.core.models import Opportunity

class TestOpportunityRepository:
    @pytest.fixture
    def repo(self, db_session):
        return OpportunityRepository(db_session)

    def test_create_and_retrieve(self, repo, sample_opportunity):
        # Create
        opp = repo.create(**sample_opportunity)
        assert opp.id is not None

        # Retrieve
        retrieved = repo.get_by_id(opp.id)
        assert retrieved.title == sample_opportunity["title"]

    def test_find_by_deadline_range(self, repo, sample_opportunity):
        from datetime import datetime, timedelta

        repo.create(**sample_opportunity)

        start = datetime.now()
        end = datetime.now() + timedelta(days=365)

        results = repo.find_by_deadline_range(start, end)
        assert len(results) >= 1

    def test_update(self, repo, sample_opportunity):
        opp = repo.create(**sample_opportunity)

        repo.update(opp.id, title="Updated Title")

        updated = repo.get_by_id(opp.id)
        assert updated.title == "Updated Title"

    def test_delete(self, repo, sample_opportunity):
        opp = repo.create(**sample_opportunity)

        repo.delete(opp.id)

        deleted = repo.get_by_id(opp.id)
        assert deleted is None
```

### 5. UI Tests

#### test_main_window.py
```python
"""UI tests for main window."""

import pytest
from pytestqt.qtbot import QtBot
from PySide6.QtCore import Qt

from curator_agent.ui.main_window import MainWindow

@pytest.fixture
def main_window(qtbot: QtBot) -> MainWindow:
    window = MainWindow()
    qtbot.addWidget(window)
    return window

class TestMainWindow:
    def test_window_title(self, main_window: MainWindow):
        assert "Curator Agent" in main_window.windowTitle()

    def test_menu_bar_exists(self, main_window: MainWindow):
        menu_bar = main_window.menuBar()
        assert menu_bar is not None

    def test_file_menu_actions(self, main_window: MainWindow):
        file_menu = main_window.findChild(QMenu, "file_menu")
        actions = [a.text() for a in file_menu.actions()]
        assert "Import..." in actions
        assert "Export..." in actions

    def test_import_dialog_opens(self, main_window: MainWindow, qtbot: QtBot):
        # Trigger import action
        qtbot.mouseClick(main_window.import_action, Qt.LeftButton)

        # Check dialog opened
        dialog = main_window.findChild(ImportDialog)
        assert dialog is not None
        assert dialog.isVisible()
```

### 6. pytest Configuration

```ini
# pytest.ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts =
    --verbose
    --cov=curator_agent
    --cov-report=html
    --cov-report=term-missing
    --cov-fail-under=80
asyncio_mode = auto

markers =
    slow: marks tests as slow (deselect with '-m "not slow"')
    integration: marks tests as integration tests
    ui: marks tests as UI tests

filterwarnings =
    ignore::DeprecationWarning
```

### 7. CI Pipeline Configuration

```yaml
# .github/workflows/test.yml
name: Tests

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -e ".[dev]"

      - name: Run linting
        run: |
          ruff check curator_agent tests
          mypy curator_agent

      - name: Run tests
        run: |
          pytest tests/unit tests/integration -v

      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage.xml
          fail_ci_if_error: true
```

## Acceptance Criteria
- [ ] Test directory structure created
- [ ] Unit tests for all core services (deduplication, relevance, date_parser, url_normalizer)
- [ ] Integration tests for repositories and database
- [ ] UI tests for main window and dialogs
- [ ] pytest.ini configured with coverage requirements
- [ ] CI pipeline runs tests on push/PR
- [ ] Code coverage >= 80%

## Coverage Targets

| Module | Target Coverage |
|--------|-----------------|
| core/services | 90% |
| core/repositories | 85% |
| utils | 95% |
| research | 75% |
| sync | 80% |
| ui | 70% |

## Dependencies
- All other PRDs (tests validate implementations)

## Estimated Scope
- Files to create: 15+
- Lines of code: ~1500
- Test cases: 100+
