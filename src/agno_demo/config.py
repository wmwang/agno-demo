"""Configuration and model factory for the Agno AgentOS demo."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# Load .env from project root if present
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    demo_mode: str = os.getenv("DEMO_MODE", "auto").lower()
    model_provider: str = os.getenv("MODEL_PROVIDER", "openai").lower()
    model_id: str = os.getenv("MODEL_ID", "")

    azure_devops_org: str = os.getenv("AZURE_DEVOPS_ORG", "")
    azure_devops_project: str = os.getenv("AZURE_DEVOPS_PROJECT", "")
    azure_devops_pat: str = os.getenv("AZURE_DEVOPS_PAT", "")

    opencode_bin: str = os.getenv("OPENCODE_BIN", "opencode")
    opencode_workspace: Path = Path(
        os.getenv("OPENCODE_WORKSPACE", str(PROJECT_ROOT / "sample_workspace"))
    ).resolve()
    opencode_model: str = os.getenv("OPENCODE_MODEL", "")
    opencode_timeout_seconds: int = int(os.getenv("OPENCODE_TIMEOUT_SECONDS", "300"))

    agentos_host: str = os.getenv("AGENTOS_HOST", "0.0.0.0")
    agentos_port: int = int(os.getenv("AGENTOS_PORT", "7777"))
    agno_db_file: str = os.getenv("AGNO_DB_FILE", str(PROJECT_ROOT / "agno_demo.db"))


def get_settings() -> Settings:
    return Settings()


def build_model(provider: str | None = None, model_id: str | None = None) -> Any:
    """Instantiate an Agno chat model based on MODEL_PROVIDER and MODEL_ID."""
    settings = get_settings()
    prov = (provider or settings.model_provider).lower()

    if prov == "anthropic":
        from agno.models.anthropic import Claude

        return Claude(id=model_id or settings.model_id or "claude-sonnet-4-5")

    if prov in ("google", "gemini"):
        from agno.models.google import Gemini

        return Gemini(id=model_id or settings.model_id or "gemini-2.5-flash")

    # Default: OpenAI
    from agno.models.openai import OpenAIChat

    return OpenAIChat(id=model_id or settings.model_id or "gpt-4o-mini")
