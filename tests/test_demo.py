"""Unit and integration tests for the Agno AgentOS AI SDLC demo."""

from __future__ import annotations

import json
from pathlib import Path

from agno.db.sqlite import SqliteDb
from fastapi.testclient import TestClient

from agno_demo.app import create_agent_os
from agno_demo.tools.azure_devops import AzureDevOpsTools
from agno_demo.tools.opencode_runner import OpenCodeTools
from agno_demo.tools.pr_review import PRReviewTools
from agno_demo.workflows import create_pbi_delivery_workflow


def test_azure_devops_mock_tools() -> None:
    az = AzureDevOpsTools(demo_mode="mock")
    assert not az.is_live

    listed = json.loads(az.list_pbis())
    assert listed["mode"] == "mock"
    assert listed["count"] >= 3

    pbi = json.loads(az.get_pbi(101))
    assert pbi["pbi"]["id"] == 101
    assert "acceptance_criteria" in pbi["pbi"]

    commented = json.loads(az.add_pbi_comment(101, "Implemented via OpenCode"))
    assert commented["status"] == "comment_added"

    updated = json.loads(az.update_pbi_state(101, "Done"))
    assert updated["new_state"] == "Done"


def test_opencode_mock_tools() -> None:
    workspace = Path(__file__).resolve().parents[1] / "sample_workspace"
    oc = OpenCodeTools(default_workspace=workspace, demo_mode="mock")
    assert not oc.is_live

    status = json.loads(oc.check_workspace_status())
    assert "app.py" in status["files"]

    run_res = json.loads(oc.run_opencode("Add /version endpoint"))
    assert run_res["mode"] == "mock"
    assert run_res["exit_code"] == 0

    test_res = json.loads(oc.run_workspace_tests())
    assert test_res["passed"] is True


def test_pr_review_mock_tools() -> None:
    pr = PRReviewTools()
    diff_res = json.loads(pr.get_pr_diff(42))
    assert diff_res["mode"] == "mock"
    assert "ADMIN_API_KEY" in diff_res["pr"]["diff"]

    post_res = json.loads(pr.post_pr_review(42, "REQUEST_CHANGES", "Hardcoded secret detected"))
    assert post_res["status"] == "review_posted"
    assert post_res["verdict"] == "REQUEST_CHANGES"


def test_deterministic_pbi_delivery_workflow(tmp_path: Path) -> None:
    workspace = Path(__file__).resolve().parents[1] / "sample_workspace"
    db = SqliteDb(db_file=str(tmp_path / "wf.db"))
    az = AzureDevOpsTools(demo_mode="mock")
    oc = OpenCodeTools(default_workspace=workspace, demo_mode="mock")

    workflow = create_pbi_delivery_workflow(db=db, azure_tools=az, opencode_tools=oc)
    result = workflow.run("Please implement PBI #101")
    payload = json.loads(result.content)
    assert payload["pbi_id"] == 101
    assert payload["tests_passed"] is True
    assert payload["azure_sync"]["status"] == "comment_added"


def test_agentos_fastapi_endpoints(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-placeholder")
    db_path = str(tmp_path / "test_agno.db")
    os_instance = create_agent_os(db_file=db_path, demo_mode="mock")
    client = TestClient(os_instance.get_app())

    health = client.get("/health")
    assert health.status_code == 200

    config = client.get("/config")
    assert config.status_code == 200
    body = config.json()
    agent_ids = {a["id"] for a in body.get("agents", [])}
    team_ids = {t["id"] for t in body.get("teams", [])}
    workflow_ids = {w["id"] for w in body.get("workflows", [])}
    assert "pbi-analyst" in agent_ids
    assert "opencode-engineer" in agent_ids
    assert "pbi-opencode-team" in team_ids
    assert "pr-review-team" in team_ids
    assert "pbi-delivery-workflow" in workflow_ids
