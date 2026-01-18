# Ralph Loop - Curator Agent

Autonomous development loop for fixing audit issues using Claude Code.

## Quick Start

```bash
cd /Users/orkhan/Documents/OMA/01.\ Projects/2026/curator-agent/ralph
./ralph.sh
```

## Files

| File | Purpose |
|------|---------|
| `PROMPT.md` | Main instructions fed to Claude each iteration |
| `@fix_plan.md` | Task checklist (16 tasks from audit) |
| `LEARNINGS.md` | Cross-session memory |
| `progress.txt` | Completion log |
| `ralph.sh` | Loop orchestration script |

## Options

```bash
./ralph.sh --max 20      # Max 20 iterations (default: 50)
./ralph.sh --timeout 30  # 30 min per iteration (default: 15)
./ralph.sh --cooldown 10 # 10s between iterations (default: 5)
```

## How It Works

```
┌─────────────────────────────────────────┐
│           ralph.sh starts               │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│    Read PROMPT.md + @fix_plan.md        │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│    Claude Code works on next task       │◄──┐
│    - Reads PRD for requirements         │   │
│    - Implements fix                     │   │
│    - Marks task complete                │   │
│    - Updates LEARNINGS.md               │   │
└──────────────────┬──────────────────────┘   │
                   │                          │
                   ▼                          │
┌─────────────────────────────────────────┐   │
│    Check completion                     │   │
│    - All tasks checked? → EXIT          │   │
│    - EXIT_SIGNAL: true? → EXIT          │   │
│    - Otherwise → LOOP                   │───┘
└─────────────────────────────────────────┘
```

## Completion Signal

When all tasks are done, Claude outputs:

```xml
<research-complete
  category="audit-fixes"
  tasks_completed="16"
  tasks_total="16"
  status="ALL_TASKS_DONE"
/>
EXIT_SIGNAL: true
```

## Task Overview

**Phase 1 - Foundation (6 tasks):**
- Custom exception hierarchy
- Structured logging setup

**Phase 2 - Core Fixes (9 tasks):**
- N+1 query fix
- Database indexes
- Thread safety
- Datetime deprecation
- URL/date validation
- Rate limiting
- Notion sync improvements

**Phase 3 - Validation (1 task):**
- Syntax verification

## Monitoring Progress

```bash
# Watch task completion
watch -n 5 'grep -c "\[x\]" @fix_plan.md'

# Tail the progress log
tail -f progress.txt

# Check last iteration output
cat last_output.txt
```

## Manual Intervention

If stuck, you can:

1. Edit `@fix_plan.md` to skip a task
2. Add notes to `LEARNINGS.md` to guide Claude
3. Adjust timeout with `--timeout 30`
4. Stop with Ctrl+C and resume later

## Related PRDs

Detailed requirements in `curator_agent/docs/PRDs/`:
- PRD-001: Exception Handling
- PRD-002: Database Performance
- PRD-003: Notion Sync
- PRD-004: Input Validation
- PRD-005: Logging
