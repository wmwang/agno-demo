# AGENTS.md — Repository Guide for Coding Agents

This repository is an **Agno (`agno==3.2.1`) + AgentOS** AI SDLC demo for DevOps, Development, and SRE teams.
If you are an internal coding agent without internet access, read [docs/AGNO_AGENTOS_GUIDE.md](docs/AGNO_AGENTOS_GUIDE.md) first for verified `agno==3.2.1` imports, `AgentOS` APIs, `Workflow` patterns, and `opencode run` usage.
If you are implementing the VB.NET → Java Spring Boot migration workflow, follow [docs/VBNET_TO_SPRINGBOOT_MIGRATION_PLAN.md](docs/VBNET_TO_SPRINGBOOT_MIGRATION_PLAN.md).

## Key Commands
- Run tests (no real API key needed): `OPENAI_API_KEY=sk-test .venv/bin/pytest -v` (Windows: `$env:OPENAI_API_KEY="sk-test"; .\.venv\Scripts\pytest.exe -v`)
- Run CLI dry-run (no LLM needed): `.venv/bin/python demo_cli.py --pbi 101 --dry-run`
- Start AgentOS server (`http://localhost:7777`): `.venv/bin/python -m agno_demo.app`

## Architecture Map
- `src/agno_demo/config.py`: Settings & multi-provider model factory (`openai` + `OPENAI_BASE_URL`, `azure` via `AzureOpenAI`, `anthropic`, `google`).
- `src/agno_demo/tools/`: Agno `Toolkit` classes (`AzureDevOpsTools`, `OpenCodeTools`, `PRReviewTools`) with automatic `mock` fallback when `DEMO_MODE=auto` or `mock`.
- `src/agno_demo/agents.py`: `pbi-analyst`, `opencode-engineer`, `pbi-opencode-team` (with `skills/pbi-delivery-sop/SKILL.md`), and `pr-review-team`.
- `src/agno_demo/workflows.py`: Deterministic `pbi-delivery-workflow` (`Step` + `Loop` test gate).
- `src/agno_demo/app.py`: `AgentOS` FastAPI entrypoint.
- `sample_workspace/`: Isolated target FastAPI project for OpenCode to edit and test.

## Rules for Agents Modifying This Repo
1. Use `agno.*` imports (never legacy `phi.*`).
2. Keep `mock` / `auto` fallback working in all toolkits so `pytest` passes without external credentials or internet access.
3. Preserve `sample_workspace/` tests passing after any changes.
