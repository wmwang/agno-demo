"""PR Review Toolkit for Multi-Agent Parallel Code Review Demo."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from agno.tools import Toolkit

from agno_demo.config import get_settings

MOCK_PRS: dict[int, dict[str, str]] = {
    42: {
        "id": "42",
        "title": "feat: add external webhook forwarder and admin token check",
        "author": "dev-engineer",
        "target_branch": "main",
        "diff": """diff --git a/app/webhook.py b/app/webhook.py
index 1a2b3c4..5d6e7f8 100644
--- a/app/webhook.py
+++ b/app/webhook.py
@@ -1,5 +1,18 @@
+import httpx
+
+ADMIN_API_KEY = "sk-live-hardcoded-secret-9988"
+
+def forward_event(url: str, payload: dict) -> dict:
+    # TODO: add retry & logging
+    res = httpx.post(url, json=payload)
+    return res.json()
+
+def verify_admin(token: str) -> bool:
+    return token == ADMIN_API_KEY
""",
    },
    43: {
        "id": "43",
        "title": "feat: add /version and /metrics endpoints with unit tests",
        "author": "ai-engineer",
        "target_branch": "main",
        "diff": """diff --git a/app.py b/app.py
@@ -10,6 +10,16 @@ def health() -> dict[str, str]:
     return {"status": "ok"}
 
+@app.get("/version")
+def version() -> dict[str, str]:
+    return {"service": "sample-service", "version": "0.1.0"}
+
diff --git a/tests/test_app.py b/tests/test_app.py
@@ -12,3 +12,8 @@ def test_health() -> None:
     res = client.get("/health")
     assert res.status_code == 200
+
+def test_version() -> None:
+    res = client.get("/version")
+    assert res.status_code == 200
""",
    },
}


class PRReviewTools(Toolkit):
    """Toolkit for fetching PR diffs (or local git diff) and posting review comments."""

    def __init__(self, workspace_path: str | Path | None = None) -> None:
        settings = get_settings()
        self.workspace = Path(workspace_path or settings.opencode_workspace).resolve()
        self._posted_reviews: list[dict[str, str]] = []

        super().__init__(
            name="pr_review_tools",
            tools=[self.get_pr_diff, self.post_pr_review],
        )

    def get_pr_diff(self, pr_id: int = 42) -> str:
        """Get the code diff for a Pull Request (or local git diff when pr_id=0).

        Args:
            pr_id: Mock PR ID (e.g. 42 or 43), or 0 to inspect local git diff in workspace.

        Returns:
            JSON string with PR metadata and unified diff.
        """
        if pr_id == 0 and (self.workspace / ".git").exists():
            proc = subprocess.run(
                ["git", "diff", "HEAD"],
                cwd=str(self.workspace),
                capture_output=True,
                text=True,
                check=False,
            )
            return json.dumps(
                {
                    "mode": "local_git",
                    "workspace": str(self.workspace),
                    "diff": proc.stdout or "(no uncommitted changes)",
                },
                ensure_ascii=False,
                indent=2,
            )

        pr = MOCK_PRS.get(pr_id)
        if not pr:
            return json.dumps(
                {"error": f"Mock PR #{pr_id} not found. Available IDs: {list(MOCK_PRS.keys())}"},
                ensure_ascii=False,
            )
        return json.dumps({"mode": "mock", "pr": pr}, ensure_ascii=False, indent=2)

    def post_pr_review(self, pr_id: int, verdict: str, summary: str) -> str:
        """Post a consolidated PR review comment.

        Args:
            pr_id: Pull Request ID.
            verdict: Review verdict (e.g. 'APPROVE', 'REQUEST_CHANGES', 'COMMENT').
            summary: Consolidated review findings.

        Returns:
            JSON string confirming the review comment was recorded.
        """
        record = {"pr_id": str(pr_id), "verdict": verdict, "summary": summary}
        self._posted_reviews.append(record)
        return json.dumps({"mode": "mock", "status": "review_posted", **record}, ensure_ascii=False, indent=2)
