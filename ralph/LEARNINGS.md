# Curator Agent - Cross-Session Learnings

This file persists knowledge across Ralph loop iterations.

---

## Codebase Patterns

### Import Style
```python
from curator_agent.core.models import Opportunity
from curator_agent.core.database import get_session
```

### Type Hints
- Uses `Mapped[]` for SQLAlchemy columns
- Uses `| None` syntax (Python 3.10+)
- Return types on all public methods

### Error Handling Pattern (Target)
```python
from curator_agent.core.exceptions import SpecificError

try:
    operation()
except SpecificError as e:
    logger.error("Context: %s", e, exc_info=True)
    raise
```

---

## File Locations Discovered

| Pattern | Location |
|---------|----------|
| SQLAlchemy models | `curator_agent/core/models.py` |
| Database session | `curator_agent/core/database.py` |
| Repositories | `curator_agent/core/repositories/*.py` |
| Services | `curator_agent/core/services/*.py` |

---

## Issues Found During Implementation

*(Updated by Ralph during execution)*

---

## Completed PRDs

### PRD-001: Exception Handling ✅
**Completed**: 2026-01-17

**Files Created:**
- `curator_agent/core/exceptions.py` - 10 custom exception classes
- `curator_agent/tests/__init__.py` - Test package init
- `curator_agent/tests/test_exceptions.py` - 18 unit tests

**Files Modified:**
- `core/database.py` - SQLAlchemyError, OSError handling
- `research/engine.py` - httpx.HTTPError, ResearchError, ScrapingError
- `scheduler/manager.py` - JobLookupError, SchedulerError
- `sync/notion_sync.py` - httpx.HTTPError, SyncError
- `utils/url_normalizer.py` - ValueError, AttributeError

**Exception Hierarchy:**
```
CuratorAgentError (base)
├── ConfigurationError
├── DatabaseError
├── SyncError
├── ResearchError
│   ├── RateLimitError
│   ├── VerificationError
│   └── ScrapingError
├── ValidationError
└── ParseError
```

---

## Decisions Made

1. **Exception hierarchy**: All custom exceptions inherit from `CuratorAgentError` base class
2. **Import pattern**: Use `from curator_agent.core.exceptions import SpecificError`

---

## Last Updated
2026-01-17 - PRD-001 complete, starting PRD-002
