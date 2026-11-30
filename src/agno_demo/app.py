"""Agno AgentOS entrypoint for the Azure DevOps PBI x OpenCode demo."""

from __future__ import annotations

from typing import Any

from agno.db.sqlite import SqliteDb
from agno.os import AgentOS

from agno_demo.agents import (
    create_opencode_engineer_agent,
    create_pbi_analyst_agent,
    create_pbi_to_opencode_team,
)
from agno_demo.config import build_model, get_settings
from agno_demo.tools.azure_devops import AzureDevOpsTools
from agno_demo.tools.opencode_runner import OpenCodeTools


def create_agent_os(
    db_file: str | None = None,
    demo_mode: str | None = None,
    model: Any = None,
) -> AgentOS:
    """Build and configure the AgentOS instance."""
    settings = get_settings()
    db = SqliteDb(db_file=db_file or settings.agno_db_file)
    resolved_model = model or build_model()

    azure_tools = AzureDevOpsTools(demo_mode=demo_mode)
    opencode_tools = OpenCodeTools(demo_mode=demo_mode)

    pbi_analyst = create_pbi_analyst_agent(model=resolved_model, db=db, azure_tools=azure_tools)
    opencode_engineer = create_opencode_engineer_agent(
        model=resolved_model, db=db, opencode_tools=opencode_tools
    )
    delivery_team = create_pbi_to_opencode_team(
        model=resolved_model,
        db=db,
        pbi_analyst=pbi_analyst,
        opencode_engineer=opencode_engineer,
    )

    return AgentOS(
        id="azure-opencode-demo",
        name="Azure DevOps x OpenCode AgentOS",
        description="Agno AgentOS demo: fetch Azure DevOps PBIs and dispatch implementation to OpenCode.",
        version="0.1.0",
        db=db,
        agents=[pbi_analyst, opencode_engineer],
        teams=[delivery_team],
    )


agent_os = create_agent_os()
app = agent_os.get_app()


def main() -> None:
    settings = get_settings()
    agent_os.serve(
        app="agno_demo.app:app",
        host=settings.agentos_host,
        port=settings.agentos_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
