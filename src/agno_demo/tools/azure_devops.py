"""Azure DevOps PBI Toolkit for Agno Agents.

Supports both live Azure DevOps REST API v7.1 (via PAT) and built-in Mock Mode
so the demo can run anywhere without requiring live credentials.
"""

from __future__ import annotations

import base64
import json
import re
from copy import deepcopy
from typing import Any

import httpx
from agno.tools import Toolkit

from agno_demo.config import get_settings

MOCK_PBIS: dict[int, dict[str, Any]] = {
    101: {
        "id": 101,
        "type": "Product Backlog Item",
        "title": "Add /version and /metrics endpoints to sample service",
        "state": "Approved",
        "assigned_to": "AI Engineering Team",
        "tags": ["backend", "observability", "demo"],
        "description": (
            "Our sample service currently only exposes /health and /items. "
            "Add a GET /version endpoint returning service name and version, "
            "and a GET /metrics endpoint returning total item count and uptime_seconds."
        ),
        "acceptance_criteria": [
            "GET /version returns HTTP 200 with JSON {'service': 'sample-service', 'version': '0.1.0'}",
            "GET /metrics returns HTTP 200 with JSON containing 'items_count' (int) and 'uptime_seconds' (float)",
            "Add pytest unit tests covering both endpoints and ensure all tests pass",
        ],
        "comments": [],
    },
    102: {
        "id": 102,
        "type": "Product Backlog Item",
        "title": "Add input validation and duplicate check when creating items",
        "state": "New",
        "assigned_to": "Unassigned",
        "tags": ["api", "validation"],
        "description": (
            "Prevent creating items with empty/whitespace-only names or duplicate names "
            "in the sample service POST /items endpoint."
        ),
        "acceptance_criteria": [
            "POST /items rejects blank names with HTTP 422",
            "POST /items rejects duplicate item names (case-insensitive) with HTTP 409",
            "Add pytest tests for blank and duplicate item names",
        ],
        "comments": [],
    },
    103: {
        "id": 103,
        "type": "Product Backlog Item",
        "title": "Support searching items by keyword query parameter",
        "state": "Committed",
        "assigned_to": "Platform Squad",
        "tags": ["search", "api"],
        "description": (
            "Update GET /items to accept an optional `q` query parameter that filters "
            "items by case-insensitive substring match on the item name."
        ),
        "acceptance_criteria": [
            "GET /items?q=foo returns only items whose name contains 'foo' (case-insensitive)",
            "GET /items without `q` continues returning all items",
            "Add pytest tests covering filtered and unfiltered queries",
        ],
        "comments": [],
    },
}


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", raw, flags=re.IGNORECASE)
    text = re.sub(r"</li>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class AzureDevOpsTools(Toolkit):
    """Toolkit for fetching and updating Azure DevOps Product Backlog Items (PBIs)."""

    def __init__(
        self,
        org: str | None = None,
        project: str | None = None,
        pat: str | None = None,
        demo_mode: str | None = None,
    ) -> None:
        settings = get_settings()
        self.org = org if org is not None else settings.azure_devops_org
        self.project = project if project is not None else settings.azure_devops_project
        self.pat = pat if pat is not None else settings.azure_devops_pat
        self.demo_mode = (demo_mode or settings.demo_mode).lower()
        self._mock_store: dict[int, dict[str, Any]] = deepcopy(MOCK_PBIS)

        super().__init__(
            name="azure_devops_tools",
            tools=[
                self.list_pbis,
                self.get_pbi,
                self.add_pbi_comment,
                self.update_pbi_state,
            ],
        )

    @property
    def is_live(self) -> bool:
        if self.demo_mode == "mock":
            return False
        has_creds = bool(self.org and self.project and self.pat)
        if self.demo_mode == "live" and not has_creds:
            raise ValueError(
                "DEMO_MODE=live requires AZURE_DEVOPS_ORG, AZURE_DEVOPS_PROJECT, and AZURE_DEVOPS_PAT."
            )
        return has_creds

    def _auth_headers(self, content_type: str = "application/json") -> dict[str, str]:
        token = base64.b64encode(f":{self.pat}".encode("utf-8")).decode("ascii")
        return {
            "Authorization": f"Basic {token}",
            "Content-Type": content_type,
        }

    def _base_url(self) -> str:
        return f"https://dev.azure.com/{self.org}/{self.project}/_apis"

    def list_pbis(self, state: str = "", top: int = 10) -> str:
        """List Product Backlog Items (PBIs) from Azure DevOps.

        Args:
            state: Optional state filter (e.g., 'New', 'Approved', 'Committed', 'Active').
            top: Maximum number of PBIs to return (default: 10).

        Returns:
            JSON string containing the list of PBIs with id, title, state, and tags.
        """
        if not self.is_live:
            items = list(self._mock_store.values())
            if state:
                items = [p for p in items if p["state"].lower() == state.lower()]
            summary = [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "state": p["state"],
                    "assigned_to": p["assigned_to"],
                    "tags": p["tags"],
                }
                for p in items[:top]
            ]
            return json.dumps({"mode": "mock", "count": len(summary), "pbis": summary}, ensure_ascii=False, indent=2)

        state_clause = f"AND [System.State] = '{state}'" if state else ""
        wiql = {
            "query": (
                "SELECT [System.Id] FROM WorkItems "
                "WHERE [System.TeamProject] = @project "
                "AND [System.WorkItemType] = 'Product Backlog Item' "
                f"{state_clause} "
                "ORDER BY [System.ChangedDate] DESC"
            )
        }
        with httpx.Client(timeout=20.0) as client:
            res = client.post(
                f"{self._base_url()}/wit/wiql?api-version=7.1&$top={top}",
                headers=self._auth_headers(),
                json=wiql,
            )
            res.raise_for_status()
            ids = [item["id"] for item in res.json().get("workItems", [])][:top]
            if not ids:
                return json.dumps({"mode": "live", "count": 0, "pbis": []}, ensure_ascii=False)

            ids_str = ",".join(str(i) for i in ids)
            fields = "System.Id,System.Title,System.State,System.AssignedTo,System.Tags"
            items_res = client.get(
                f"{self._base_url()}/wit/workitems?ids={ids_str}&fields={fields}&api-version=7.1",
                headers=self._auth_headers(),
            )
            items_res.raise_for_status()
            pbis = []
            for wi in items_res.json().get("value", []):
                f = wi.get("fields", {})
                assigned = f.get("System.AssignedTo", {})
                pbis.append(
                    {
                        "id": wi["id"],
                        "title": f.get("System.Title", ""),
                        "state": f.get("System.State", ""),
                        "assigned_to": assigned.get("displayName", "Unassigned") if isinstance(assigned, dict) else str(assigned),
                        "tags": [t.strip() for t in f.get("System.Tags", "").split(";") if t.strip()],
                    }
                )
            return json.dumps({"mode": "live", "count": len(pbis), "pbis": pbis}, ensure_ascii=False, indent=2)

    def get_pbi(self, work_item_id: int) -> str:
        """Fetch full details of a specific Azure DevOps PBI by work item ID.

        Args:
            work_item_id: The numeric ID of the Product Backlog Item (e.g., 101).

        Returns:
            JSON string with full PBI details including title, description, and acceptance criteria.
        """
        if not self.is_live:
            pbi = self._mock_store.get(work_item_id)
            if not pbi:
                return json.dumps(
                    {"error": f"Mock PBI {work_item_id} not found. Available IDs: {list(self._mock_store.keys())}"},
                    ensure_ascii=False,
                )
            return json.dumps({"mode": "mock", "pbi": pbi}, ensure_ascii=False, indent=2)

        with httpx.Client(timeout=20.0) as client:
            res = client.get(
                f"{self._base_url()}/wit/workitems/{work_item_id}?api-version=7.1",
                headers=self._auth_headers(),
            )
            res.raise_for_status()
            wi = res.json()
            f = wi.get("fields", {})
            assigned = f.get("System.AssignedTo", {})
            data = {
                "id": wi["id"],
                "type": f.get("System.WorkItemType", "Product Backlog Item"),
                "title": f.get("System.Title", ""),
                "state": f.get("System.State", ""),
                "assigned_to": assigned.get("displayName", "Unassigned") if isinstance(assigned, dict) else str(assigned),
                "tags": [t.strip() for t in f.get("System.Tags", "").split(";") if t.strip()],
                "description": _strip_html(f.get("System.Description")),
                "acceptance_criteria": _strip_html(f.get("Microsoft.VSTS.Common.AcceptanceCriteria")),
            }
            return json.dumps({"mode": "live", "pbi": data}, ensure_ascii=False, indent=2)

    def add_pbi_comment(self, work_item_id: int, comment: str) -> str:
        """Add an implementation status comment to an Azure DevOps PBI.

        Args:
            work_item_id: The numeric ID of the PBI.
            comment: The comment text to post on the work item.

        Returns:
            JSON string confirming the comment was added.
        """
        if not self.is_live:
            pbi = self._mock_store.get(work_item_id)
            if not pbi:
                return json.dumps({"error": f"Mock PBI {work_item_id} not found."})
            pbi["comments"].append(comment)
            return json.dumps(
                {"mode": "mock", "work_item_id": work_item_id, "status": "comment_added", "comment": comment},
                ensure_ascii=False,
                indent=2,
            )

        with httpx.Client(timeout=20.0) as client:
            res = client.post(
                f"{self._base_url()}/wit/workitems/{work_item_id}/comments?api-version=7.1-preview.4",
                headers=self._auth_headers(),
                json={"text": comment},
            )
            res.raise_for_status()
            return json.dumps(
                {"mode": "live", "work_item_id": work_item_id, "status": "comment_added"},
                ensure_ascii=False,
                indent=2,
            )

    def update_pbi_state(self, work_item_id: int, new_state: str) -> str:
        """Update the workflow state of an Azure DevOps PBI.

        Args:
            work_item_id: The numeric ID of the PBI.
            new_state: Target state (e.g., 'Committed', 'Active', 'Done').

        Returns:
            JSON string confirming the state update.
        """
        if not self.is_live:
            pbi = self._mock_store.get(work_item_id)
            if not pbi:
                return json.dumps({"error": f"Mock PBI {work_item_id} not found."})
            old_state = pbi["state"]
            pbi["state"] = new_state
            return json.dumps(
                {"mode": "mock", "work_item_id": work_item_id, "old_state": old_state, "new_state": new_state},
                ensure_ascii=False,
                indent=2,
            )

        patch = [{"op": "add", "path": "/fields/System.State", "value": new_state}]
        with httpx.Client(timeout=20.0) as client:
            res = client.patch(
                f"{self._base_url()}/wit/workitems/{work_item_id}?api-version=7.1",
                headers=self._auth_headers(content_type="application/json-patch+json"),
                json=patch,
            )
            res.raise_for_status()
            return json.dumps(
                {"mode": "live", "work_item_id": work_item_id, "new_state": new_state},
                ensure_ascii=False,
                indent=2,
            )
