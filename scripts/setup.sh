#!/usr/bin/env bash
# MiMo Content Studio — Setup Script
# Validates environment, creates virtual environment, installs dependencies.
#
# Usage: bash scripts/setup.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; }

cd "$PROJECT_DIR"

# ── 1. Check Python version ──────────────────────────────────────────
info "Checking Python version..."
PYTHON=""
for cmd in python3.12 python3.11 python3.10 python3; do
    if command -v "$cmd" &>/dev/null; then
        version=$("$cmd" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
        major=$("$cmd" -c "import sys; print(sys.version_info.major)")
        minor=$("$cmd" -c "import sys; print(sys.version_info.minor)")
        if [[ "$major" -ge 3 && "$minor" -ge 10 ]]; then
            PYTHON="$cmd"
            info "Found Python $version ($cmd)"
            break
        fi
    fi
done

if [[ -z "$PYTHON" ]]; then
    error "Python 3.10+ is required but not found."
    error "Install Python 3.10+ and re-run this script."
    exit 1
fi

# ── 2. Create virtual environment ─────────────────────────────────────
VENV_DIR="$PROJECT_DIR/venv"
if [[ -d "$VENV_DIR" ]]; then
    warn "Virtual environment already exists at $VENV_DIR"
else
    info "Creating virtual environment..."
    "$PYTHON" -m venv "$VENV_DIR"
    info "Virtual environment created."
fi

# Activate
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
info "Activated virtual environment: $(which python)"

# ── 3. Install dependencies ──────────────────────────────────────────
info "Installing dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q
info "Dependencies installed."

# ── 4. Copy .env if not present ──────────────────────────────────────
if [[ -f "$PROJECT_DIR/.env" ]]; then
    warn ".env file already exists — skipping copy."
else
    if [[ -f "$PROJECT_DIR/.env.example" ]]; then
        cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
        info "Copied .env.example → .env"
        warn "Edit .env and set your MIMO_API_KEY before running the pipeline."
    else
        warn ".env.example not found — create .env manually."
    fi
fi

# ── 5. Validate configuration ────────────────────────────────────────
info "Validating configuration..."
VALIDATION=$(python -c "
from src.config import load_config
c = load_config()
errors = c.validate()
if errors:
    for e in errors:
        print(f'WARNING: {e}')
else:
    print('OK')
" 2>&1) || true

if echo "$VALIDATION" | grep -q "OK"; then
    info "Configuration is valid."
else
    warn "Configuration issues found:"
    echo "$VALIDATION" | while read -r line; do
        warn "  $line"
    done
fi

# ── 6. Create output directory ────────────────────────────────────────
mkdir -p "$PROJECT_DIR/output"
info "Output directory ready: $PROJECT_DIR/output"

# ── Done ──────────────────────────────────────────────────────────────
echo ""
info "Setup complete! 🚀"
echo ""
echo "  Next steps:"
echo "    1. Edit .env and set MIMO_API_KEY"
echo "    2. Activate the venv:  source venv/bin/activate"
echo "    3. Run the studio:     python -m src.pipeline.orchestrator"
echo ""
echo "  Part of the MiMo V2.5 100T Token Creator Program"
echo ""
