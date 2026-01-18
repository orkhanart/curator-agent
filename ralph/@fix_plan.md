# Curator Agent - Audit Fix Plan

## Status: 6/53 Complete

---

## Phase 1: Foundation ✅

### PRD-001: Exception Handling ✅ COMPLETE
- [x] **Task 1**: Create `curator_agent/core/exceptions.py` with custom exception hierarchy
- [x] **Task 2**: Replace broad exception handling in `core/database.py`
- [x] **Task 3**: Replace broad exception handling in `research/engine.py`
- [x] **Task 4**: Replace broad exception handling in `scheduler/manager.py`
- [x] **Task 5**: Replace broad exception handling in `sync/notion_sync.py`
- [x] **Task 6**: Replace broad exception handling in `utils/url_normalizer.py`

---

## Phase 2: Database & Performance

### PRD-002: Database Performance
- [ ] **Task 7**: Fix N+1 query in `OpportunityRepository.find_duplicates()` - use indexed queries
- [ ] **Task 8**: Add `normalized_title` column to Opportunity model for deduplication
- [ ] **Task 9**: Add missing indexes to `Application` model (opportunity_id, status, deadline)
- [ ] **Task 10**: Fix thread-safe database initialization in `core/database.py` (double-check locking)
- [ ] **Task 11**: Replace deprecated `datetime.utcnow()` with `datetime.now(datetime.UTC)`
- [ ] **Task 12**: Configure Alembic - create `alembic.ini` and `migrations/` directory
- [ ] **Task 13**: Create initial Alembic migration script

---

## Phase 3: Input Validation & Security

### PRD-004: Input Validation
- [ ] **Task 14**: Create `curator_agent/utils/validators.py` with `validate_url()` function
- [ ] **Task 15**: Add URL blocklist (blocked TLDs, blocked domains)
- [ ] **Task 16**: Fix fuzzy date parsing in `utils/date_parser.py` - add `validate_parsed_date()`
- [ ] **Task 17**: Add duration detection to prevent "2-3 days" misinterpretation
- [ ] **Task 18**: Create `curator_agent/utils/rate_limiter.py` with token bucket implementation
- [ ] **Task 19**: Add configuration validation in `config.py` (pydantic validators)
- [ ] **Task 20**: Add unit tests for validators

---

## Phase 4: Notion Sync

### PRD-003: Notion Sync Improvements
- [ ] **Task 21**: Fix silent failures in `sync/notion_sync.py` - add logging when not configured
- [ ] **Task 22**: Add `SyncStatus` dataclass and `SyncState` enum
- [ ] **Task 23**: Add retry logic with exponential backoff (tenacity)
- [ ] **Task 24**: Add pagination limits to `sync/notion_client.py` (MAX_RESULTS=1000)
- [ ] **Task 25**: Implement sync audit trail using `SyncLog` table
- [ ] **Task 26**: Add callback system for UI notifications
- [ ] **Task 27**: Add progress reporting during sync

---

## Phase 5: Logging & Observability

### PRD-005: Logging
- [ ] **Task 28**: Create `curator_agent/core/logging_config.py` with StructuredFormatter
- [ ] **Task 29**: Add `get_logger()` helper function
- [ ] **Task 30**: Add loggers to `research/engine.py`
- [ ] **Task 31**: Add loggers to `research/scraper.py`
- [ ] **Task 32**: Add loggers to `core/repositories/*.py`
- [ ] **Task 33**: Add loggers to `sync/notion_sync.py`
- [ ] **Task 34**: Add loggers to `scheduler/manager.py`
- [ ] **Task 35**: Create `curator_agent/core/audit.py` for audit logging
- [ ] **Task 36**: Create `curator_agent/utils/timing.py` for performance timing
- [ ] **Task 37**: Configure log rotation (10MB, 5 backups)

---

## Phase 6: UI Completion

### PRD-006: UI
- [ ] **Task 38**: Create `curator_agent/ui/dialogs/import_dialog.py`
- [ ] **Task 39**: Create `curator_agent/ui/dialogs/export_dialog.py`
- [ ] **Task 40**: Create `curator_agent/ui/dialogs/settings_dialog.py`
- [ ] **Task 41**: Update `curator_agent/ui/widgets/research_panel.py` with progress display
- [ ] **Task 42**: Add type hints to all UI modules
- [ ] **Task 43**: Wire dialogs into main_window.py menu actions
- [ ] **Task 44**: Add error dialogs for failure cases

---

## Phase 7: Testing

### PRD-007: Testing Infrastructure
- [ ] **Task 45**: Create `tests/` directory structure with conftest.py
- [ ] **Task 46**: Create shared fixtures (db_session, sample_opportunity, mocks)
- [ ] **Task 47**: Write unit tests for `services/deduplication.py`
- [ ] **Task 48**: Write unit tests for `services/relevance.py`
- [ ] **Task 49**: Write unit tests for `utils/date_parser.py`
- [ ] **Task 50**: Write unit tests for `utils/url_normalizer.py`
- [ ] **Task 51**: Write integration tests for repositories
- [ ] **Task 52**: Create `pytest.ini` with coverage configuration
- [ ] **Task 53**: Verify all tests pass with `pytest`

---

## Completion Signal

When all 53 tasks are checked `[x]`, output:
```
<research-complete
  category="audit-fixes"
  tasks_completed="53"
  tasks_total="53"
  status="ALL_TASKS_DONE"
/>
EXIT_SIGNAL: true
```

---

## Notes

- PRD-008 (Entity Model Refactoring) deferred - depends on PRD-002 completion
- Each task maps to a specific PRD section - read the PRD first!
- Update LEARNINGS.md with any patterns discovered
- Run `python -m py_compile <file>` after each modification to verify syntax
