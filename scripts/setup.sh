#!/usr/bin/env bash
set -euo pipefail

# Portable one-command setup for any Mac/Linux machine
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

uv sync --extra providers --extra dev

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example (edit it to add your LLM API key / Azure DevOps PAT)."
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. Run tests:          uv run pytest"
echo "  2. Run CLI dry-run:    uv run python demo_cli.py --pbi 101 --dry-run"
echo "  3. Start AgentOS API:  uv run python -m agno_demo.app"
echo "     Then open http://localhost:7777/docs or connect via https://os.agno.com"
