#!/usr/bin/env bash
set -euo pipefail

# Portable setup for Mac / Linux (supports corporate/offline environments)
# Flags:
#   --with-opencode   Also install OpenCode CLI via npm (uses your npm registry)
#   --pip             Use standard python venv + pip instead of uv (ideal for internal pip mirrors)
WITH_OPENCODE=false
USE_PIP=false
for arg in "$@"; do
  case "$arg" in
    --with-opencode) WITH_OPENCODE=true ;;
    --pip) USE_PIP=true ;;
  esac
done

# If uv is available and --pip was not forced, use uv; otherwise fall back to python venv + pip
if [ "$USE_PIP" = false ] && command -v uv >/dev/null 2>&1; then
  echo "Using uv (set UV_DEFAULT_INDEX if using an internal PyPI mirror)..."
  uv sync --extra providers --extra dev
else
  echo "Using standard Python venv + pip (respects internal pip.conf / PIP_INDEX_URL)..."
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -e ".[providers,dev]"
fi

if [ "$WITH_OPENCODE" = true ] && ! command -v opencode >/dev/null 2>&1; then
  if command -v npm >/dev/null 2>&1; then
    echo "Installing OpenCode CLI via npm (uses configured npm registry)..."
    npm install -g opencode-ai
  else
    echo "Warning: npm not found. Install Node.js or OpenCode from your internal software center."
  fi
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example (edit it with your internal LLM endpoint)."
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. Run tests:          OPENAI_API_KEY=sk-test .venv/bin/pytest -v"
echo "  2. Run CLI dry-run:    .venv/bin/python demo_cli.py --pbi 101 --dry-run"
echo "  3. Start AgentOS API:  .venv/bin/python -m agno_demo.app"
echo "     Then open http://localhost:7777/docs (100% local Swagger UI)"
