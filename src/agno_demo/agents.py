"""Agno Agents and Team definitions for AI SDLC demos."""

from __future__ import annotations

from typing import Any

from agno.agent import Agent
from agno.db.base import BaseDb
from agno.skills import LocalSkills, Skills
from agno.team import Team

from agno_demo.config import PROJECT_ROOT
from agno_demo.tools.azure_devops import AzureDevOpsTools
from agno_demo.tools.opencode_runner import OpenCodeTools
from agno_demo.tools.pr_review import PRReviewTools


def _load_team_skills() -> Skills | None:
    skills_dir = PROJECT_ROOT / "skills"
    if skills_dir.exists():
        return Skills(loaders=[LocalSkills(str(skills_dir))])
    return None


def create_pbi_analyst_agent(
    model: Any,
    db: BaseDb,
    azure_tools: AzureDevOpsTools | None = None,
) -> Agent:
    """Create the Azure DevOps PBI Analyst agent."""
    tools = azure_tools or AzureDevOpsTools()
    return Agent(
        id="pbi-analyst",
        name="Azure DevOps PBI Analyst",
        role="Fetch and analyze Azure DevOps Product Backlog Items (PBIs)",
        description="Connects to Azure DevOps to list/fetch PBIs, extract acceptance criteria, and update ticket status.",
        model=model,
        db=db,
        tools=[tools],
        instructions=[
            "You are an Azure DevOps PBI Analyst.",
            "Use `list_pbis` to discover backlog items and `get_pbi` to retrieve full details.",
            "Always extract clear technical requirements and acceptance criteria so an engineer can implement them.",
            "When requested, use `add_pbi_comment` or `update_pbi_state` to sync progress back to Azure DevOps.",
        ],
        markdown=True,
        add_history_to_context=True,
    )


def create_opencode_engineer_agent(
    model: Any,
    db: BaseDb,
    opencode_tools: OpenCodeTools | None = None,
) -> Agent:
    """Create the OpenCode Implementation Engineer agent."""
    tools = opencode_tools or OpenCodeTools()
    return Agent(
        id="opencode-engineer",
        name="OpenCode Implementation Engineer",
        role="Dispatch coding tasks to OpenCode CLI and verify tests",
        description="Inspects the target workspace, dispatches implementation prompts to OpenCode CLI, and runs pytest.",
        model=model,
        db=db,
        tools=[tools],
        instructions=[
            "You are a Software Implementation Engineer powered by OpenCode.",
            "Before making changes, inspect the workspace with `check_workspace_status`.",
            "Use `run_opencode` with a clear, self-contained prompt including all acceptance criteria.",
            "After OpenCode finishes, run `run_workspace_tests` and `check_workspace_status` to verify the result.",
        ],
        markdown=True,
        add_history_to_context=True,
    )


def create_pbi_to_opencode_team(
    model: Any,
    db: BaseDb,
    pbi_analyst: Agent | None = None,
    opencode_engineer: Agent | None = None,
) -> Team:
    """Create a coordinated Agno Team: Azure DevOps PBI -> OpenCode Implementation."""
    analyst = pbi_analyst or create_pbi_analyst_agent(model=model, db=db)
    engineer = opencode_engineer or create_opencode_engineer_agent(model=model, db=db)

    return Team(
        id="pbi-opencode-team",
        name="PBI-to-OpenCode Delivery Team",
        description=(
            "End-to-end engineering team that fetches an Azure DevOps PBI, "
            "plans the implementation, dispatches it to OpenCode, verifies tests, "
            "and reports results back to the PBI."
        ),
        model=model,
        db=db,
        members=[analyst, engineer],
        skills=_load_team_skills(),
        instructions=[
            "Follow the team `pbi-delivery-sop` skill when available.",
            "Coordinate the end-to-end delivery of an Azure DevOps PBI:",
            "1. Ask the Azure DevOps PBI Analyst to fetch the requested PBI (or list available PBIs if no ID was given).",
            "2. Summarize the requirements and acceptance criteria clearly.",
            "3. Delegate implementation to the OpenCode Implementation Engineer (`run_opencode` + `run_workspace_tests`).",
            "4. Ask the Azure DevOps PBI Analyst to post a concise implementation summary comment to the PBI.",
            "Present a clear final report showing PBI details, OpenCode execution output, test results, and PBI update status.",
        ],
        markdown=True,
        show_members_responses=True,
        add_history_to_context=True,
    )


def create_pr_review_team(
    model: Any,
    db: BaseDb,
    pr_tools: PRReviewTools | None = None,
) -> Team:
    """Create a Multi-Agent Parallel PR Review Team (Quality + Security + Ops)."""
    tools = pr_tools or PRReviewTools()

    code_quality = Agent(
        id="code-quality-reviewer",
        name="Code Quality Reviewer",
        role="Review code maintainability, typing, error handling, and unit tests",
        model=model,
        db=db,
        instructions=[
            "Review the PR diff for code readability, type annotations, edge-case handling, and unit test coverage.",
            "Return concise, actionable findings with severity (HIGH/MEDIUM/LOW).",
        ],
        markdown=True,
    )

    security_auditor = Agent(
        id="security-auditor",
        name="Security & Secrets Auditor",
        role="Detect hardcoded secrets, auth flaws, injection risks, and unsafe defaults",
        model=model,
        db=db,
        instructions=[
            "Audit the PR diff for hardcoded credentials/API keys, auth bypasses, SSRF/injection risks, and sensitive data exposure.",
            "Flag any hardcoded secret as CRITICAL.",
        ],
        markdown=True,
    )

    ops_reviewer = Agent(
        id="ops-readiness-reviewer",
        name="Ops & Reliability Reviewer",
        role="Check timeouts, retries, structured logging, observability, and rollback safety",
        model=model,
        db=db,
        instructions=[
            "Review the PR diff from an SRE/DevOps perspective: HTTP client timeouts, retry/backoff, logging, and failure modes.",
            "Call out missing timeouts on outbound HTTP calls or missing observability.",
        ],
        markdown=True,
    )

    return Team(
        id="pr-review-team",
        name="Multi-Agent PR Review Gate",
        description=(
            "Parallel AI SDLC code review gate: fetches a PR diff and delegates to "
            "Code Quality, Security, and Ops Readiness reviewers simultaneously."
        ),
        model=model,
        db=db,
        tools=[tools],
        members=[code_quality, security_auditor, ops_reviewer],
        delegate_to_all_members=True,
        instructions=[
            "1. Use `get_pr_diff` to fetch the requested PR diff (default pr_id=42 if not specified).",
            "2. Share the full diff with ALL review members (Code Quality, Security, Ops Readiness).",
            "3. Synthesize their findings into a structured Markdown report with an overall verdict (APPROVE or REQUEST_CHANGES).",
            "4. Call `post_pr_review` to record the consolidated verdict and summary.",
        ],
        markdown=True,
        show_members_responses=True,
        add_history_to_context=True,
    )
