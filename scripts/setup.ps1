# Portable setup for Windows PowerShell (supports corporate/offline environments)
param(
    [switch]$WithOpenCode,
    [switch]$UsePip
)

$ErrorActionPreference = "Stop"

if (-not $UsePip -and (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Using uv (set UV_DEFAULT_INDEX if using an internal PyPI mirror)..."
    uv sync --extra providers --extra dev
} else {
    Write-Host "Using standard Python venv + pip (respects internal pip.ini / PIP_INDEX_URL)..."
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\pip.exe install -e ".[providers,dev]"
}

if ($WithOpenCode -and -not (Get-Command opencode -ErrorAction SilentlyContinue)) {
    if (Get-Command npm -ErrorAction SilentlyContinue) {
        Write-Host "Installing OpenCode CLI via npm (uses configured npm registry)..."
        npm install -g opencode-ai
    } else {
        Write-Warning "npm not found. Install Node.js or OpenCode from your internal software center."
    }
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (edit it with your internal LLM endpoint)."
}

Write-Host ""
Write-Host "Setup complete! Next steps:"
Write-Host "  1. Run tests:          `$env:OPENAI_API_KEY='sk-test'; .\.venv\Scripts\pytest.exe -v"
Write-Host "  2. Run CLI dry-run:    .\.venv\Scripts\python.exe demo_cli.py --pbi 101 --dry-run"
Write-Host "  3. Start AgentOS API:  .\.venv\Scripts\python.exe -m agno_demo.app"
Write-Host "     Then open http://localhost:7777/docs (100% local Swagger UI)"
