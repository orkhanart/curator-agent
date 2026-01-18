#!/bin/bash
#
# research-loop.sh - Ralph-style autonomous research orchestration
#
# Runs each research category in sequence with fresh Claude contexts.
# Each iteration reads progress.txt for learnings from previous runs.
#
# Usage:
#   ./scripts/research-loop.sh                    # Run all categories
#   ./scripts/research-loop.sh residencies grants # Run specific categories
#   ./scripts/research-loop.sh --parallel         # Run all in parallel (experimental)
#

set -e

# Configuration
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOGS_DIR="$PROJECT_DIR/logs"
DATA_DIR="$PROJECT_DIR/data"
PROGRESS_FILE="$DATA_DIR/progress.txt"
LEARNINGS_FILE="$DATA_DIR/LEARNINGS.md"

# All available research categories
ALL_CATEGORIES=(
    "residencies"
    "grants"
    "festivals"
    "exhibitions"
    "biennales"
    "fairs"
    "galleries"
    "curators"
    "awards"
    "conferences"
    "fellowships"
)

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Ensure directories exist
mkdir -p "$LOGS_DIR"
mkdir -p "$DATA_DIR/opportunities"

# Logging functions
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

# Header
print_header() {
    echo ""
    echo "╔════════════════════════════════════════════════════════════╗"
    echo "║           CURATOR AGENT - Research Loop                    ║"
    echo "║           Ralph-Style Autonomous Orchestration             ║"
    echo "╚════════════════════════════════════════════════════════════╝"
    echo ""
}

# Append to progress file
append_progress() {
    local category="$1"
    local status="$2"
    local found="$3"
    local notes="$4"

    cat >> "$PROGRESS_FILE" << EOF

### Iteration: $category - $(date '+%Y-%m-%d %H:%M')
- **Status**: $status
- **Opportunities Found**: $found
- **Notes**: $notes
- **Log**: logs/research-$category-$(date '+%Y%m%d').log

---
EOF
}

# Run a single research category
run_research() {
    local category="$1"
    local log_file="$LOGS_DIR/research-$category-$(date '+%Y%m%d-%H%M%S').log"

    log_info "Starting research: $category"
    log_info "Log file: $log_file"

    # Build the prompt
    local prompt="Read data/progress.txt and data/LEARNINGS.md first to understand previous findings and patterns.

Then run /research-$category with the deep search protocol.

After completing:
1. Report found opportunities with this signal:
   <research-complete category=\"$category\" found=\"X\" verified=\"Y\" failed=\"Z\"/>

2. Update data/LEARNINGS.md if you discovered:
   - New effective search queries
   - Failed URLs to skip
   - False positive patterns

3. Append a summary to data/progress.txt"

    # Run Claude with the prompt
    if command -v claude &> /dev/null; then
        echo "$prompt" | claude --print 2>&1 | tee "$log_file"

        # Check for completion signal
        if grep -q "<research-complete" "$log_file"; then
            local found=$(grep -oP 'found="\K[^"]+' "$log_file" | tail -1)
            log_success "$category complete - found $found opportunities"
            append_progress "$category" "COMPLETE" "$found" "See log for details"
            return 0
        else
            log_warning "$category finished without completion signal"
            append_progress "$category" "INCOMPLETE" "?" "No completion signal found"
            return 1
        fi
    else
        log_error "Claude CLI not found. Please install: npm install -g @anthropic-ai/claude-code"
        return 1
    fi
}

# Run all categories sequentially
run_sequential() {
    local categories=("$@")
    local total=${#categories[@]}
    local completed=0
    local failed=0

    log_info "Running $total categories sequentially"
    echo ""

    for i in "${!categories[@]}"; do
        local category="${categories[$i]}"
        local num=$((i + 1))

        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "  Category $num/$total: $category"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

        if run_research "$category"; then
            ((completed++))
        else
            ((failed++))
        fi

        echo ""

        # Brief pause between iterations to avoid rate limiting
        if [ $num -lt $total ]; then
            log_info "Pausing 5 seconds before next category..."
            sleep 5
        fi
    done

    return $failed
}

# Run merge after all research completes
run_merge() {
    log_info "Running merge to consolidate findings..."

    if python3 "$PROJECT_DIR/scripts/merge_and_sync.py" --verbose; then
        log_success "Merge complete"
    else
        log_error "Merge failed"
        return 1
    fi
}

# Print summary
print_summary() {
    local completed="$1"
    local failed="$2"
    local total="$3"

    echo ""
    echo "╔════════════════════════════════════════════════════════════╗"
    echo "║                    RESEARCH COMPLETE                       ║"
    echo "╠════════════════════════════════════════════════════════════╣"
    printf "║  Categories Completed: %-35s ║\n" "$completed/$total"
    printf "║  Categories Failed:    %-35s ║\n" "$failed"
    echo "╠════════════════════════════════════════════════════════════╣"
    echo "║  Next Steps:                                               ║"
    echo "║  1. Review logs in logs/                                   ║"
    echo "║  2. Check data/opportunities.json for new entries          ║"
    echo "║  3. Run /sync-notion to push to Notion                     ║"
    echo "╚════════════════════════════════════════════════════════════╝"
    echo ""
}

# Main execution
main() {
    print_header

    # Parse arguments
    local categories=()
    local parallel=false

    for arg in "$@"; do
        case "$arg" in
            --parallel)
                parallel=true
                ;;
            --help|-h)
                echo "Usage: $0 [categories...] [--parallel]"
                echo ""
                echo "Categories: ${ALL_CATEGORIES[*]}"
                echo ""
                echo "Options:"
                echo "  --parallel    Run all categories in parallel (experimental)"
                echo "  --help        Show this help"
                exit 0
                ;;
            *)
                categories+=("$arg")
                ;;
        esac
    done

    # Default to all categories if none specified
    if [ ${#categories[@]} -eq 0 ]; then
        categories=("${ALL_CATEGORIES[@]}")
    fi

    local total=${#categories[@]}
    local start_time=$(date +%s)

    log_info "Research loop starting at $(date)"
    log_info "Categories to process: ${categories[*]}"
    echo ""

    # Record start in progress file
    cat >> "$PROGRESS_FILE" << EOF

================================================================================
## Research Loop Started - $(date '+%Y-%m-%d %H:%M')
================================================================================
Categories: ${categories[*]}
Mode: $([ "$parallel" = true ] && echo "parallel" || echo "sequential")

EOF

    # Run research
    local failed=0
    if [ "$parallel" = true ]; then
        log_warning "Parallel mode is experimental and may hit rate limits"
        # TODO: Implement parallel execution
        run_sequential "${categories[@]}"
        failed=$?
    else
        run_sequential "${categories[@]}"
        failed=$?
    fi

    local completed=$((total - failed))

    # Run merge
    run_merge

    # Calculate duration
    local end_time=$(date +%s)
    local duration=$((end_time - start_time))
    local minutes=$((duration / 60))
    local seconds=$((duration % 60))

    log_info "Total duration: ${minutes}m ${seconds}s"

    # Record completion in progress file
    cat >> "$PROGRESS_FILE" << EOF

================================================================================
## Research Loop Completed - $(date '+%Y-%m-%d %H:%M')
================================================================================
- Completed: $completed/$total categories
- Failed: $failed
- Duration: ${minutes}m ${seconds}s
- Merge: Complete

EOF

    print_summary "$completed" "$failed" "$total"

    # Exit with number of failures
    exit $failed
}

# Run main
main "$@"
