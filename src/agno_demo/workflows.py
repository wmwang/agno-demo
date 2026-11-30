"""Deterministic AI SDLC Workflow: Fetch PBI -> OpenCode Loop + Test Gate -> Sync PBI."""

from __future__ import annotations

import json
import re

from agno.db.base import BaseDb
from agno.workflow import Loop, Step, StepInput, StepOutput, Workflow

from agno_demo.tools.azure_devops import AzureDevOpsTools
from agno_demo.tools.opencode_runner import OpenCodeTools


def _extract_pbi_id(text: str | None, default: int = 101) -> int:
    if not text:
        return default
    match = re.search(r"\b(\d{2,6})\b", str(text))
    return int(match.group(1)) if match else default


def create_pbi_delivery_workflow(
    db: BaseDb,
    azure_tools: AzureDevOpsTools | None = None,
    opencode_tools: OpenCodeTools | None = None,
) -> Workflow:
    """Create a deterministic PBI delivery workflow with an automated test-retry loop.

    Demonstrates Agno's deterministic orchestration (zero wasted LLM tokens for fixed steps,
    bounded retry loop until tests pass, and clean status sync back to Azure DevOps).
    """
    az = azure_tools or AzureDevOpsTools()
    oc = opencode_tools or OpenCodeTools()

    def fetch_pbi_step(step_input: StepInput) -> StepOutput:
        raw_input = step_input.input if isinstance(step_input.input, str) else json.dumps(step_input.input)
        pbi_id = _extract_pbi_id(raw_input, default=101)
        pbi_json = az.get_pbi(pbi_id)
        data = json.loads(pbi_json)
        if "error" in data:
            return StepOutput(content=pbi_json, success=False, error=data["error"])
        return StepOutput(content=pbi_json, success=True)

    def opencode_implement_step(step_input: StepInput) -> StepOutput:
        prev = step_input.previous_step_content or "{}"
        try:
            pbi_data = json.loads(prev).get("pbi", {})
        except Exception:
            pbi_data = {"id": 101, "title": str(prev)}

        prompt = (
            f"Implement Azure DevOps PBI #{pbi_data.get('id', 101)}: {pbi_data.get('title', '')}\n\n"
            f"Description:\n{pbi_data.get('description', '')}\n\n"
            f"Acceptance Criteria:\n{pbi_data.get('acceptance_criteria', '')}"
        )
        res = oc.run_opencode(task_prompt=prompt)
        return StepOutput(content=res, success=True)

    def run_tests_step(step_input: StepInput) -> StepOutput:
        res_json = oc.run_workspace_tests()
        res = json.loads(res_json)
        return StepOutput(content=res_json, success=bool(res.get("passed")))

    def tests_passed_condition(outputs: list[StepOutput]) -> bool:
        for out in reversed(outputs):
            if isinstance(out.content, str):
                try:
                    data = json.loads(out.content)
                    if "passed" in data:
                        return bool(data["passed"])
                except Exception:
                    pass
        return False

    def sync_pbi_step(step_input: StepInput) -> StepOutput:
        fetch_out = step_input.get_step_content("fetch-pbi") or "{}"
        pbi_id = _extract_pbi_id(fetch_out, default=101)
        test_out = step_input.previous_step_content or "{}"
        try:
            passed = json.loads(test_out).get("passed", False)
        except Exception:
            passed = False

        comment = (
            f"[Agno Workflow] PBI #{pbi_id} processed via OpenCode. "
            f"Automated test gate passed={passed}."
        )
        sync_res = az.add_pbi_comment(pbi_id, comment)
        return StepOutput(
            content=json.dumps(
                {
                    "pbi_id": pbi_id,
                    "tests_passed": passed,
                    "azure_sync": json.loads(sync_res),
                },
                ensure_ascii=False,
                indent=2,
            ),
            success=passed,
        )

    return Workflow(
        id="pbi-delivery-workflow",
        name="Deterministic PBI Delivery Workflow",
        description=(
            "Deterministic AI SDLC pipeline: Fetch Azure DevOps PBI -> "
            "OpenCode Implementation & Pytest Retry Loop (max 3) -> Sync PBI Comment."
        ),
        db=db,
        steps=[
            Step(
                name="fetch-pbi",
                description="Fetch PBI details from Azure DevOps",
                executor=fetch_pbi_step,
            ),
            Loop(
                name="implement-and-verify",
                description="Run OpenCode and verify workspace pytest (retry up to 3 times)",
                max_iterations=3,
                end_condition=tests_passed_condition,
                steps=[
                    Step(name="opencode-implement", executor=opencode_implement_step),
                    Step(name="run-tests", executor=run_tests_step),
                ],
            ),
            Step(
                name="sync-pbi-status",
                description="Post test & implementation summary back to Azure DevOps PBI",
                executor=sync_pbi_step,
            ),
        ],
    )
