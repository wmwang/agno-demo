"""CLI demo runner for Agno AgentOS: Azure DevOps PBI -> OpenCode.

Usage:
  uv run python demo_cli.py --list
  uv run python demo_cli.py --pbi 101 --dry-run
  uv run python demo_cli.py --pbi 101
"""

from __future__ import annotations

import argparse
import json
import sys

from agno.db.sqlite import SqliteDb

from agno_demo.agents import create_pbi_to_opencode_team
from agno_demo.config import build_model, get_settings
from agno_demo.tools.azure_devops import AzureDevOpsTools
from agno_demo.tools.opencode_runner import OpenCodeTools


def run_dry_run(pbi_id: int) -> int:
    """Run the PBI -> OpenCode pipeline directly without calling an LLM API."""
    az = AzureDevOpsTools()
    oc = OpenCodeTools()

    print(f"\n[1/4] Fetching PBI #{pbi_id} from Azure DevOps (live={az.is_live})...")
    pbi_raw = az.get_pbi(pbi_id)
    pbi_data = json.loads(pbi_raw)
    if "error" in pbi_data:
        print(f"Error: {pbi_data['error']}")
        return 1

    pbi = pbi_data["pbi"]
    print(f"  Title: {pbi['title']}")
    print(f"  State: {pbi['state']}")

    prompt = (
        f"Implement Azure DevOps PBI #{pbi['id']}: {pbi['title']}\n\n"
        f"Description:\n{pbi.get('description', '')}\n\n"
        f"Acceptance Criteria:\n{pbi.get('acceptance_criteria', '')}\n"
    )

    print(f"\n[2/4] Dispatching to OpenCode (live={oc.is_live})...")
    oc_result = json.loads(oc.run_opencode(task_prompt=prompt))
    print(json.dumps(oc_result, ensure_ascii=False, indent=2))

    print("\n[3/4] Running workspace tests...")
    test_result = json.loads(oc.run_workspace_tests())
    print(json.dumps(test_result, ensure_ascii=False, indent=2))

    print("\n[4/4] Posting status comment back to PBI...")
    comment_result = json.loads(
        az.add_pbi_comment(
            pbi_id,
            f"Agno x OpenCode processed PBI #{pbi_id} (tests_passed={test_result['passed']}).",
        )
    )
    print(json.dumps(comment_result, ensure_ascii=False, indent=2))
    return 0 if test_result["passed"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Agno x Azure DevOps PBI x OpenCode Demo CLI")
    parser.add_argument("--list", action="store_true", help="List available PBIs")
    parser.add_argument("--pbi", type=int, default=101, help="PBI work item ID to implement (default: 101)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run tool pipeline directly without calling an LLM API key",
    )
    args = parser.parse_args()

    if args.list:
        az = AzureDevOpsTools()
        print(az.list_pbis())
        return 0

    if args.dry_run:
        return run_dry_run(args.pbi)

    settings = get_settings()
    db = SqliteDb(db_file=settings.agno_db_file)
    model = build_model()
    team = create_pbi_to_opencode_team(model=model, db=db)

    prompt = (
        f"Please fetch Azure DevOps PBI #{args.pbi}, analyze its acceptance criteria, "
        "dispatch the implementation to OpenCode in the sample workspace, "
        "run the workspace tests, and post a summary comment back to the PBI."
    )
    team.print_response(prompt, stream=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
