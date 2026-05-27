#!/usr/bin/env bash
# MiMo Content Studio — Batch Processing Script
# Run the content pipeline on multiple topics from a file or arguments.
#
# Usage:
#   bash scripts/batch_run.sh "Topic 1" "Topic 2" "Topic 3"
#   bash scripts/batch_run.sh --file topics.txt
#   bash scripts/batch_run.sh --file topics.txt --type video_script --style educational

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }
step()  { echo -e "${BLUE}[STEP]${NC}  $*"; }

# ── Defaults ──────────────────────────────────────────────────────────
CONTENT_TYPE="article"
STYLE="professional"
TOPICS=()
TOPICS_FILE=""

# ── Parse arguments ───────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --file)
            TOPICS_FILE="$2"
            shift 2
            ;;
        --type)
            CONTENT_TYPE="$2"
            shift 2
            ;;
        --style)
            STYLE="$2"
            shift 2
            ;;
        --help|-h)
            echo "MiMo Content Studio — Batch Runner"
            echo ""
            echo "Usage:"
            echo "  bash scripts/batch_run.sh [OPTIONS] [TOPIC...]"
            echo ""
            echo "Options:"
            echo "  --file FILE    Read topics from FILE (one per line)"
            echo "  --type TYPE    Content type: article, video_script, podcast_script, social_media, newsletter"
            echo "  --style STYLE  Tone style: professional, casual, educational, entertaining, persuasive"
            echo "  --help         Show this help"
            echo ""
            echo "Examples:"
            echo "  bash scripts/batch_run.sh 'AI in education' 'Future of work'"
            echo "  bash scripts/batch_run.sh --file topics.txt --type video_script --style educational"
            exit 0
            ;;
        *)
            TOPICS+=("$1")
            shift
            ;;
    esac
done

# ── Load topics from file if specified ────────────────────────────────
if [[ -n "$TOPICS_FILE" ]]; then
    if [[ ! -f "$TOPICS_FILE" ]]; then
        error "Topics file not found: $TOPICS_FILE"
        exit 1
    fi
    while IFS= read -r line; do
        # Skip empty lines and comments
        [[ -z "$line" || "$line" =~ ^# ]] && continue
        TOPICS+=("$line")
    done < "$TOPICS_FILE"
fi

if [[ ${#TOPICS[@]} -eq 0 ]]; then
    error "No topics specified. Use --file or pass topics as arguments."
    echo "Run with --help for usage."
    exit 1
fi

# ── Activate venv ────────────────────────────────────────────────────
if [[ -f "$PROJECT_DIR/venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$PROJECT_DIR/venv/bin/activate"
else
    warn "No virtual environment found. Run scripts/setup.sh first."
fi

# ── Run batch ─────────────────────────────────────────────────────────
info "Starting batch run: ${#TOPICS[@]} topics"
info "Content type: $CONTENT_TYPE | Style: $STYLE"
echo ""

TOTAL=${#TOPICS[@]}
SUCCESS=0
FAILED=0
START_TIME=$(date +%s)

for i in "${!TOPICS[@]}"; do
    TOPIC="${TOPICS[$i]}"
    NUM=$((i + 1))
    step "[$NUM/$TOTAL] Processing: $TOPIC"

    if python -c "
import sys
sys.path.insert(0, '$PROJECT_DIR')
from src.pipeline.orchestrator import PipelineOrchestrator
from src.models.schemas import ContentType

orch = PipelineOrchestrator()
package = orch.run(
    topic='$TOPIC',
    content_type=ContentType('$CONTENT_TYPE'),
    style='$STYLE',
)
path = orch.export_package(package)
print(f'Output: {path}')
print(f'Tokens: {package.total_tokens_used} | Calls: {package.total_api_calls} | Cost: \${package.total_cost_usd:.4f}')
" 2>&1; then
        SUCCESS=$((SUCCESS + 1))
        info "✓ Completed: $TOPIC"
    else
        FAILED=$((FAILED + 1))
        error "✗ Failed: $TOPIC"
    fi
    echo ""
done

# ── Summary ───────────────────────────────────────────────────────────
END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
info "Batch complete!"
echo "  Topics:   $TOTAL"
echo "  Success:  $SUCCESS"
echo "  Failed:   $FAILED"
echo "  Duration: ${ELAPSED}s"
echo ""
echo "  Output:   $PROJECT_DIR/output/"
echo "  Logs:     Check output/ for analytics reports"
echo ""
echo "  MiMo V2.5 — 100T Token Creator Program"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

[[ $FAILED -gt 0 ]] && exit 1
exit 0
