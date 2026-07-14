"""Prompt-suite harness — expose the existing 21-prompt generic suite as a reusable API.

Implementation plan §8.1: the current prompt text + Python check scripts become a reusable
evaluation harness used in two places — CI evaluation and in-workflow validation. This module
does the *discovery + validation* half (framework-agnostic, no agent required); driving the
agent over the suite for CI lives in ``tests/evals``.

It reads the suite in place from ``tests/prompt_test_suite_generic/`` (single source of truth —
we do not copy the prompts).
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from laser_agent.config import get_settings


@dataclass(frozen=True)
class PromptCase:
    label: str  # e.g. "p04"
    prompt: str
    check_path: Path
    category: str  # from the "# category:" line-1 tag on the validator


def suite_dir() -> Path:
    return get_settings().repo_root / "tests" / "prompt_test_suite_generic"


def _read_category(check_path: Path) -> str:
    try:
        first = check_path.read_text(encoding="utf-8").splitlines()[0]
    except (OSError, IndexError):
        return "unknown"
    if first.startswith("# category:"):
        return first.split(":", 1)[1].strip()
    return "unknown"


def discover_cases() -> list[PromptCase]:
    """Return every (prompt, validator, category) triple in the generic suite, ordered by label."""
    base = suite_dir()
    prompts_dir = base / "prompts"
    validation_dir = base / "validation"
    cases: list[PromptCase] = []
    for prompt_file in sorted(prompts_dir.glob("p*_prompt.txt")):
        label = prompt_file.name.split("_", 1)[0]
        check_path = validation_dir / f"{label}_check.py"
        if not check_path.exists():
            continue
        cases.append(
            PromptCase(
                label=label,
                prompt=prompt_file.read_text(encoding="utf-8").strip(),
                check_path=check_path,
                category=_read_category(check_path),
            )
        )
    return cases


def validate_out_file(case: PromptCase, out_path: Path, python: str | None = None) -> tuple[bool, str]:
    """Run a suite validator against a captured ``.out`` file. Returns (passed, message).

    The validator contract (from the suite): exit 0 = pass, non-zero = fail; the first stdout
    line is a human-readable ``OK: ...`` / ``INVALID: ...`` message.
    """
    python = python or sys.executable
    proc = subprocess.run(
        [python, str(case.check_path), str(out_path)],
        capture_output=True,
        text=True,
    )
    lines = (proc.stdout or proc.stderr).strip().splitlines()
    return proc.returncode == 0, (lines[0] if lines else "(no validator output)")


if __name__ == "__main__":  # pragma: no cover - quick discovery sanity check
    cases = discover_cases()
    print(f"Discovered {len(cases)} prompt cases in {suite_dir()}:")
    for c in cases:
        print(f"  {c.label}  [{c.category}]  {c.prompt[:70]}...")
