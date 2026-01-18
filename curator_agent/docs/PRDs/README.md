# Curator Agent - Product Requirements Documents

## Overview
These PRDs address issues identified in the January 2026 codebase audit. They are ordered by dependency (earlier PRDs enable later ones).

## PRD Index

| PRD | Title | Priority | Scope | Dependencies |
|-----|-------|----------|-------|--------------|
| [PRD-001](PRD-001-exception-handling.md) | Exception Handling & Custom Exceptions | Critical | 6 files, ~200 LOC | None |
| [PRD-002](PRD-002-database-performance.md) | Database Performance & Migrations | Critical | 4 files, ~300 LOC | PRD-001 |
| [PRD-003](PRD-003-notion-sync-improvements.md) | Notion Sync Improvements | High | 3 files, ~200 LOC | PRD-001 |
| [PRD-004](PRD-004-input-validation-security.md) | Input Validation & Security | High | 3 files, ~400 LOC | PRD-001 |
| [PRD-005](PRD-005-logging-observability.md) | Logging & Observability | High | 15+ files, ~300 LOC | None |
| [PRD-006](PRD-006-ui-completion.md) | UI Completion | Medium | 8 files, ~800 LOC | PRD-001, PRD-005 |
| [PRD-007](PRD-007-testing-infrastructure.md) | Testing Infrastructure | High | 15+ files, ~1500 LOC | All |
| [PRD-008](PRD-008-entity-model-refactoring.md) | Entity Model Refactoring | High | 8 files, ~600 LOC | PRD-001, PRD-002 |
| [PRD-009](PRD-009-entity-research-integration.md) | Entity Research Integration | High | 7 files, ~500 LOC | PRD-008 |
| [PRD-010](PRD-010-entity-ui-views.md) | Entity UI Views | Medium | 10 files, ~800 LOC | PRD-006, PRD-008 |

## Recommended Implementation Order

```
Phase 1: Foundation
├── PRD-001: Exception Handling (enables proper error handling everywhere)
└── PRD-005: Logging (enables debugging for all subsequent work)

Phase 2: Core Fixes
├── PRD-002: Database Performance (critical N+1 fix, migrations)
├── PRD-003: Notion Sync (user-facing reliability)
└── PRD-004: Input Validation (security hardening)

Phase 3: Completion
├── PRD-006: UI Completion (user experience)
└── PRD-007: Testing (quality assurance)

Phase 4: Entity Architecture
├── PRD-008: Entity Model Refactoring (separate entity types into distinct tables)
├── PRD-009: Entity Research Integration (route research to correct entities)
└── PRD-010: Entity UI Views (dedicated views for institutions, events, contacts, partnerships)
```

## Quick Stats

| Metric | Value |
|--------|-------|
| Total PRDs | 10 |
| Files to modify | ~55 |
| New files | ~35 |
| Estimated LOC | ~5,600 |
| Test cases needed | 150+ |

## Key Issues Addressed

### Critical (Fix before production)
- [x] PRD-001: Broad exception handling (11 instances)
- [x] PRD-002: N+1 query in `find_duplicates()` (O(N) memory)
- [x] PRD-002: Missing database migrations
- [x] PRD-003: Silent Notion configuration failures

### High Priority
- [x] PRD-004: Fuzzy date parsing misinterpretation risk
- [x] PRD-004: Rate limiting not enforced
- [x] PRD-005: No structured logging
- [x] PRD-007: Zero test coverage

### Medium Priority
- [x] PRD-002: Deprecated `datetime.utcnow()` usage
- [x] PRD-006: 7 UI TODO placeholders
- [x] PRD-006: 10% type hint coverage in UI

### Entity Architecture (New)
- [x] PRD-008: Mixed entity types in single Opportunity table
- [x] PRD-008: Missing relationships between entities (institutions → events)
- [x] PRD-009: Research engine routes all results to Opportunity table
- [x] PRD-009: No entity-specific deduplication
- [x] PRD-010: No dedicated views for institutions, events, contacts, partnerships

## Success Metrics

After implementing all PRDs:

| Metric | Current | Target |
|--------|---------|--------|
| Test coverage | 0% | 80%+ |
| Type hint coverage | 70% | 95%+ |
| Broad exception handlers | 11 | 0 |
| find_duplicates() memory | O(N) | O(1) |
| UI feature completion | 50% | 100% |
| Logging coverage | 15% | 100% |
| Entity types in correct tables | 0% | 100% |
| Entity-specific views | 1 (Opportunities) | 5 |
| Research routing accuracy | 0% | 100% |

## Review Schedule

- Weekly progress review
- PRD completion sign-off required before merging
- Integration testing after each phase
