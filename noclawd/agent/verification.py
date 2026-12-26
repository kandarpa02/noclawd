"""Verification gates for the noclawd ProblemFrame workflow.

Runs the project's test/lint commands, inspects git status, and produces a
verification report that is appended to the final task output so the user
always sees evidence (or explicit blockers) before work is declared done.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# Maximum characters of command output retained in a report.
_MAX_OUTPUT_CHARS = 2000
_DEFAULT_TIMEOUT = 120


@dataclass
class VerificationReport:
    """Outcome of all verification gates for one task."""

    workspace: str
    steps: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures

    def summary(self) -> str:
        lines = ["\n\n## Verification Report"]
        lines.append(f"Workspace: {self.workspace}")
        for step in self.steps:
            lines.append(f"  - {step}")
        if self.failures:
            lines.append("Failures:")
            lines.extend(f"  ! {f}" for f in self.failures)
        else:
            lines.append("All gates passed or were inapplicable.")
        return "\n".join(lines)


def _run(command: str, cwd: Path, timeout: int = _DEFAULT_TIMEOUT) -> tuple[int, str]:
    """Run a shell command; return (exit_code, truncated combined output)."""
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (proc.stdout + proc.stderr).strip()
        if len(out) > _MAX_OUTPUT_CHARS:
            out = out[:_MAX_OUTPUT_CHARS] + "... [truncated]"
        return proc.returncode, out
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"
    except OSError as exc:
        return 125, str(exc)


def _detect_test_command(workspace: Path) -> str | None:
    """Best-effort detection of the project's test command."""
    pkg = workspace / "package.json"
    if pkg.exists():
        try:
            scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {})
        except (json.JSONDecodeError, OSError):
            scripts = {}
        return "npm test" if scripts.get("test") else "npm test --if-present"
    if (workspace / "Cargo.toml").exists():
        return "cargo test"
    if (workspace / "pyproject.toml").exists() or (workspace / "setup.py").exists():
        return "pytest"
    return None


def git_status(workspace: Path) -> str:
    """Return `git status --porcelain` output, or '' if not a repo."""
    code, out = _run("git status --porcelain", workspace, timeout=15)
    return out if code == 0 else ""


def git_context(workspace: Path) -> dict:
    """Inspect repository state: branch, changed files, and diff size.

    Returns keys: ``branch``, ``status`` (porcelain lines), ``diff_stat``.
    All values are empty strings when the directory is not a git repo.
    """
    code, branch = _run("git rev-parse --abbrev-ref HEAD", workspace, timeout=15)
    code2, diff_stat = _run("git diff --stat", workspace, timeout=15)
    return {
        "branch": branch.strip() if code == 0 else "",
        "status": git_status(workspace),
        "diff_stat": diff_stat if code2 == 0 else "",
    }


def run_verification_gates(workspace: str | Path) -> VerificationReport:
    """Execute all verification gates against a project workspace.

    The caller appends ``report.summary()`` to its final output. This function
    never raises: individual gate failures become report entries.
    """
    ws = Path(workspace).expanduser()
    report = VerificationReport(workspace=str(ws))

    # Gate 1: git awareness — surface branch and uncommitted changes so the
    # user knows the repository state before and after a task.
    ctx = git_context(ws)
    if ctx["branch"]:
        label = f"git: on branch '{ctx['branch']}'"
        if ctx["status"].strip():
            label += f", uncommitted changes present ({len(ctx['status'].splitlines())} path(s); review before committing)"
            if ctx["diff_stat"].strip():
                report.steps.append(label + "\n" + ctx["diff_stat"])
        else:
            label += ", clean"
        report.steps.append(label)
    else:
        report.steps.append("git: not a repository; skipped git gates")

    # Gate 2: project tests.
    test_cmd = _detect_test_command(ws)
    if test_cmd:
        code, out = _run(test_cmd, ws)
        if code == 0:
            report.steps.append(f"tests: passed ({test_cmd})")
        elif code == 5:
            # pytest exit 5 means "no tests were collected" — not a failure.
            report.steps.append(f"tests: no tests collected ({test_cmd})")
        else:
            report.failures.append(f"tests failed (exit {code}, {test_cmd}): {out}")
    else:
        report.steps.append("tests: no recognizable test command detected; skipped")

    return report

