"""Dry-run sandbox — execute generated code in a subprocess with a timeout.

Deliberately minimal for M0: run the script in an isolated working directory with a wall-clock
timeout and capture stdout/stderr/exit code. Stronger isolation (resource limits, containers)
is a later hardening item. Execution is opt-in — the workflow only calls this when a dry-run
is requested, and never for untrusted third-party input in M0.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from laser_agent.schemas.validation import ValidationResult


@dataclass
class RunResult:
    stdout: str
    stderr: str
    returncode: int
    timed_out: bool


def run_code(code: str, timeout_s: int = 120, python: str | None = None) -> RunResult:
    """Execute ``code`` as a script in a temp dir; capture output. Never raises on failure."""
    python = python or sys.executable
    with tempfile.TemporaryDirectory(prefix="laser_agent_sandbox_") as tmp:
        script = Path(tmp) / "generated.py"
        script.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(
                [python, str(script)],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            return RunResult(proc.stdout, proc.stderr, proc.returncode, timed_out=False)
        except subprocess.TimeoutExpired as exc:
            return RunResult(exc.stdout or "", (exc.stderr or "") + f"\nTimeout after {timeout_s}s", -1, True)


def dry_run(code: str, timeout_s: int = 120, python: str | None = None) -> ValidationResult:
    """Run the code and report a ValidationResult (does not assert scientific correctness)."""
    result = run_code(code, timeout_s=timeout_s, python=python)
    if result.timed_out:
        return ValidationResult(
            name="dry_run",
            status="failed",
            message=f"Execution timed out after {timeout_s}s.",
            details={"returncode": result.returncode},
        )
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-15:])
        return ValidationResult(
            name="dry_run",
            status="failed",
            message=f"Script exited with code {result.returncode}.",
            details={"stderr_tail": tail},
        )
    return ValidationResult(
        name="dry_run",
        status="passed",
        message="Script executed without error.",
        details={"stdout_tail": "\n".join(result.stdout.strip().splitlines()[-15:])},
    )
