#!/bin/bash
#
# Ralph Loop for Curator Agent (macOS compatible)
# Autonomous development loop using Claude Code
#
# Usage:
#   ./ralph.sh              # Run with defaults
#   ./ralph.sh --max 20     # Max 20 iterations
#

set -e

# Configuration
PROJECT_DIR="/Users/orkhan/Documents/OMA/01. Projects/2026/curator-agent"
RALPH_DIR="$PROJECT_DIR/ralph"
PROMPT_FILE="$RALPH_DIR/PROMPT.md"
FIX_PLAN="$RALPH_DIR/@fix_plan.md"
PROGRESS_LOG="$RALPH_DIR/progress.txt"
LEARNINGS="$RALPH_DIR/LEARNINGS.md"
OUTPUT_FILE="$RALPH_DIR/last_output.txt"

# Defaults
MAX_ITERATIONS=50
COOLDOWN_SECONDS=5

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --max)
            MAX_ITERATIONS="$2"
            shift 2
            ;;
        --cooldown)
            COOLDOWN_SECONDS="$2"
            shift 2
            ;;
        --help)
            echo "Ralph Loop for Curator Agent (macOS)"
            echo ""
            echo "Usage: ./ralph.sh [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --max N        Maximum iterations (default: 50)"
            echo "  --cooldown N   Seconds between iterations (default: 5)"
            echo "  --help         Show this help"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_completion() {
    # Check if EXIT_SIGNAL in output
    if [ -f "$OUTPUT_FILE" ] && grep -q "EXIT_SIGNAL: true" "$OUTPUT_FILE" 2>/dev/null; then
        return 0
    fi

    # Check if all checkboxes are checked
    local unchecked=$(grep -c "^\- \[ \]" "$FIX_PLAN" 2>/dev/null || echo "0")
    if [ "$unchecked" -eq 0 ]; then
        return 0
    fi

    return 1
}

count_completed() {
    grep -c "^\- \[x\]" "$FIX_PLAN" 2>/dev/null || echo "0"
}

count_total() {
    grep -c "^\- \[" "$FIX_PLAN" 2>/dev/null || echo "0"
}

# Header
echo ""
echo "╔════════════════════════════════════════════════════════════╗"
echo "║        RALPH LOOP - Curator Agent Fixes (macOS)           ║"
echo "╠════════════════════════════════════════════════════════════╣"
echo "║  Max iterations: $(printf '%-4s' $MAX_ITERATIONS)                                      ║"
echo "║  Cooldown:       $(printf '%-4s' $COOLDOWN_SECONDS) seconds                               ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Verify files exist
if [ ! -f "$PROMPT_FILE" ]; then
    log_error "PROMPT.md not found at $PROMPT_FILE"
    exit 1
fi

if [ ! -f "$FIX_PLAN" ]; then
    log_error "@fix_plan.md not found at $FIX_PLAN"
    exit 1
fi

# Change to project directory
cd "$PROJECT_DIR"

# Main loop
iteration=1
start_time=$(date +%s)

while [ $iteration -le $MAX_ITERATIONS ]; do
    completed=$(count_completed)
    total=$(count_total)

    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    log_info "Iteration $iteration/$MAX_ITERATIONS | Tasks: $completed/$total complete"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    # Run Claude Code with the prompt file as input
    log_info "Starting Claude Code..."

    # Run claude with the prompt, capture output
    # Using 'claude' directly without timeout - it will run until done
    set +e
    claude --print "$(cat "$PROMPT_FILE")" 2>&1 | tee "$OUTPUT_FILE"
    exit_code=$?
    set -e

    # Check for completion
    if check_completion; then
        end_time=$(date +%s)
        duration=$((end_time - start_time))

        echo ""
        echo "╔════════════════════════════════════════════════════════════╗"
        echo "║                    ALL TASKS COMPLETE!                     ║"
        echo "╠════════════════════════════════════════════════════════════╣"
        echo "║  Iterations: $(printf '%-4s' $iteration)                                        ║"
        echo "║  Duration:   $(printf '%-4s' $((duration / 60))) minutes                               ║"
        echo "║  Tasks:      $(printf '%-4s' $(count_completed))/$(printf '%-4s' $(count_total))                                       ║"
        echo "╚════════════════════════════════════════════════════════════╝"
        echo ""

        # Log completion
        echo "[$(date '+%Y-%m-%d %H:%M')] LOOP COMPLETE - $iteration iterations, $((duration / 60)) minutes" >> "$PROGRESS_LOG"

        log_success "Ralph loop finished successfully!"
        exit 0
    fi

    # Check for no progress (circuit breaker)
    new_completed=$(count_completed)
    if [ "$new_completed" -eq "$completed" ] && [ $iteration -gt 3 ]; then
        log_warning "No progress in last iteration. Checking for stuck state..."
    fi

    # Cooldown
    log_info "Cooling down for ${COOLDOWN_SECONDS}s..."
    sleep "$COOLDOWN_SECONDS"

    ((iteration++))
done

# Max iterations reached
log_warning "Max iterations ($MAX_ITERATIONS) reached without completion"
echo "[$(date '+%Y-%m-%d %H:%M')] MAX ITERATIONS - stopped at $iteration" >> "$PROGRESS_LOG"
exit 1
