# Curator Agent - Autonomous Development Loop

## Mission
You are working on the `curator_agent` Python application - a desktop app for tracking art opportunities. Your goal is to systematically fix issues identified in the January 2026 audit.

## Current Working Directory
`/Users/orkhan/Documents/OMA/01. Projects/2026/curator-agent`

## Project Context
- **Stack**: Python 3.11+, PySide6 (Qt), SQLAlchemy, SQLite, httpx, APScheduler
- **Architecture**: Layered (UI → Services → Repositories → Database)
- **Total Files**: 51 Python files, ~8,000 lines of code

## Your Task
Work through the `@fix_plan.md` file systematically. For each task:

1. **Read the relevant PRD** in `curator_agent/docs/PRDs/` for detailed requirements
2. **Read the existing code** before making changes
3. **Implement the fix** following the PRD specifications
4. **Verify the fix** works (run tests if available, check imports, syntax)
5. **Mark the task complete** in `@fix_plan.md` by changing `[ ]` to `[x]`
6. **Update LEARNINGS.md** with any discoveries or patterns found

## Completion Criteria

Output this EXACT signal when ALL tasks in @fix_plan.md are marked complete:

```
<research-complete
  category="audit-fixes"
  tasks_completed="53"
  tasks_total="53"
  status="ALL_TASKS_DONE"
/>
EXIT_SIGNAL: true
```

## Rules

### DO:
- Work on ONE task at a time
- Read files before editing them
- Follow the PRD specifications exactly
- Write clean, typed Python code
- Add docstrings to new functions/classes
- Update @fix_plan.md after completing each task
- Log discoveries in LEARNINGS.md

### DON'T:
- Skip reading the relevant PRD
- Make changes outside the current task scope
- Add features not in the PRDs
- Leave incomplete implementations
- Forget to mark tasks complete

## File Locations

| File | Purpose |
|------|---------|
| `ralph/@fix_plan.md` | Task checklist (update this!) |
| `ralph/LEARNINGS.md` | Cross-session memory |
| `curator_agent/docs/PRDs/` | Detailed requirements |
| `curator_agent/core/` | Models, DB, repositories, services |
| `curator_agent/research/` | Research engine, scrapers |
| `curator_agent/sync/` | Notion integration |
| `curator_agent/ui/` | PySide6 GUI |
| `curator_agent/utils/` | Utilities |

## Progress Tracking

After completing each task, append to `ralph/progress.txt`:
```
[YYYY-MM-DD HH:MM] Task N complete: <brief description>
```

## Start Here

1. Read `ralph/@fix_plan.md` to see current progress
2. Find the first unchecked `[ ]` task
3. Read the corresponding PRD
4. Implement the fix
5. Mark complete and continue

Begin now.
