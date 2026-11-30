#!/usr/bin/env bash
set -euo pipefail

# Portable one-command setup for Mac / Linux
# Pass --with-opencode to also install OpenCode CLI via npm.
WITH_OPENCODE=false
for arg in "$@"; do
  if [ "$arg" = "--with-opencode" ]; then
    WITH_OPENCODE=true
  fi
done

if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

uv sync --extra providers --extra dev

if [ "$WITH_OPENCODE" = true ] && ! command -v opencode >/dev/null 2>&1; then
  if command -v npm >/dev/null 2>&1; then
    echo "Installing OpenCode CLI via npm..."
    npm install -g opencode-ai
  else
    echo "Warning: npm not found. Install Node.js or OpenCode manually from https://opencode.ai"
  fi
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example (edit it to add your LLM endpoint/API key)."
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. Run tests:          OPENAI_API_KEY=sk-test uv run pytest -v"
echo "  2. Run CLI dry-run:    uv run python demo_cli.py --pbi 101 --dry-run"
echo "  3. Start AgentOS API:  uv run python -m agno_demo.app"
echo "     Then open http://localhost:7777/docs or connect via https://os.agno.com"
