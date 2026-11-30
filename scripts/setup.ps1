# Portable one-command setup for Windows (PowerShell)
param(
    [switch]$WithOpenCode
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv..."
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

uv sync --extra providers --extra dev

if ($WithOpenCode -and -not (Get-Command opencode -ErrorAction SilentlyContinue)) {
    if (Get-Command npm -ErrorAction SilentlyContinue) {
        Write-Host "Installing OpenCode CLI via npm..."
        npm install -g opencode-ai
    } else {
        Write-Warning "npm not found. Install Node.js or install OpenCode manually from https://opencode.ai"
    }
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (edit it to add your LLM endpoint/API key)."
}

Write-Host ""
Write-Host "Setup complete! Next steps:"
Write-Host "  1. Run tests:          `$env:OPENAI_API_KEY='sk-test'; uv run pytest -v"
Write-Host "  2. Run CLI dry-run:    uv run python demo_cli.py --pbi 101 --dry-run"
Write-Host "  3. Start AgentOS API:  uv run python -m agno_demo.app"
Write-Host "     Then open http://localhost:7777/docs or connect via https://os.agno.com"
