"""OpenCode CLI Runner Toolkit for Agno Agents.

Dispatches coding tasks to `opencode run "<prompt>"` in headless mode,
with automatic fallback to Mock Mode when `opencode` is not installed
or DEMO_MODE=mock.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from agno.tools import Toolkit

from agno_demo.config import get_settings


class OpenCodeTools(Toolkit):
    """Toolkit for dispatching implementation tasks to OpenCode CLI."""

    def __init__(
        self,
        opencode_bin: str | None = None,
        default_workspace: str | Path | None = None,
        default_model: str | None = None,
        timeout_seconds: int | None = None,
        demo_mode: str | None = None,
    ) -> None:
        settings = get_settings()
        self.opencode_bin = opencode_bin or settings.opencode_bin
        self.default_workspace = Path(default_workspace or settings.opencode_workspace).resolve()
        self.default_model = default_model if default_model is not None else settings.opencode_model
        self.timeout_seconds = timeout_seconds or settings.opencode_timeout_seconds
        self.demo_mode = (demo_mode or settings.demo_mode).lower()

        super().__init__(
            name="opencode_tools",
            tools=[
                self.run_opencode,
                self.check_workspace_status,
                self.run_workspace_tests,
            ],
        )

    def _resolve_workspace(self, workspace_path: str = "") -> Path:
        target = Path(workspace_path).resolve() if workspace_path else self.default_workspace
        if not target.exists():
            raise FileNotFoundError(f"Workspace path does not exist: {target}")
        return target

    @property
    def is_live(self) -> bool:
        if self.demo_mode == "mock":
            return False
        opencode_path = shutil.which(self.opencode_bin)
        if self.demo_mode == "live" and not opencode_path:
            raise FileNotFoundError(
                f"DEMO_MODE=live requires '{self.opencode_bin}' CLI in PATH. "
                "Install OpenCode (https://opencode.ai) or set DEMO_MODE=auto."
            )
        return opencode_path is not None

    def run_opencode(
        self,
        task_prompt: str,
        workspace_path: str = "",
        model: str = "",
    ) -> str:
        """Dispatch an implementation task to OpenCode CLI in headless mode.

        Args:
            task_prompt: Detailed implementation instructions derived from the PBI.
            workspace_path: Optional path to the target repository (defaults to OPENCODE_WORKSPACE).
            model: Optional OpenCode model string (e.g. 'anthropic/claude-sonnet-4-5').

        Returns:
            JSON string with execution mode, command, exit code, and output summary.
        """
        workspace = self._resolve_workspace(workspace_path)
        selected_model = model or self.default_model

        cmd = [self.opencode_bin, "run"]
        if selected_model:
            cmd.extend(["-m", selected_model])
        cmd.append(task_prompt)

        if not self.is_live:
            return json.dumps(
                {
                    "mode": "mock",
                    "workspace": str(workspace),
                    "command": " ".join(cmd[:3]) + f' "{task_prompt[:120]}..."',
                    "exit_code": 0,
                    "summary": (
                        "[Mock OpenCode] Simulated headless implementation completed. "
                        "Install `opencode` CLI and set DEMO_MODE=auto|live to run against real files."
                    ),
                    "prompt_received": task_prompt,
                },
                ensure_ascii=False,
                indent=2,
            )

        proc = subprocess.run(
            cmd,
            cwd=str(workspace),
            capture_output=True,
            text=True,
            timeout=self.timeout_seconds,
            check=False,
        )
        return json.dumps(
            {
                "mode": "live",
                "workspace": str(workspace),
                "command": cmd[:-1] + ["<prompt>"],
                "exit_code": proc.returncode,
                "stdout": proc.stdout[-4000:],
                "stderr": proc.stderr[-2000:],
            },
            ensure_ascii=False,
            indent=2,
        )

    def check_workspace_status(self, workspace_path: str = "") -> str:
        """Inspect files and git status in the target OpenCode workspace.

        Args:
            workspace_path: Optional path to the target repository.

        Returns:
            JSON string listing workspace files and git status/diff summary if git is initialized.
        """
        workspace = self._resolve_workspace(workspace_path)
        files = sorted(
            str(p.relative_to(workspace))
            for p in workspace.rglob("*")
            if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
        )

        git_status = ""
        if (workspace / ".git").exists():
            res = subprocess.run(
                ["git", "status", "--short"],
                cwd=str(workspace),
                capture_output=True,
                text=True,
                check=False,
            )
            git_status = res.stdout.strip()

        return json.dumps(
            {
                "workspace": str(workspace),
                "files": files,
                "git_status": git_status or "(clean or not a git repo)",
            },
            ensure_ascii=False,
            indent=2,
        )

    def run_workspace_tests(self, workspace_path: str = "") -> str:
        """Run pytest in the target workspace to verify implementation changes.

        Args:
            workspace_path: Optional path to the target repository.

        Returns:
            JSON string with pytest exit code and output.
        """
        workspace = self._resolve_workspace(workspace_path)
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=str(workspace),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        return json.dumps(
            {
                "workspace": str(workspace),
                "exit_code": proc.returncode,
                "passed": proc.returncode == 0,
                "stdout": proc.stdout[-3000:],
                "stderr": proc.stderr[-1500:],
            },
            ensure_ascii=False,
            indent=2,
        )
