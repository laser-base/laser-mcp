"""Shared helpers for prompt output validators."""

import re
import sys
from pathlib import Path


def load_stdout(out_path: str) -> str:
    """Read the stdout section from a .out file."""
    text = Path(out_path).read_text()
    m = re.search(r"=== stdout ===(.*?)(?:=== stderr ===|=== exit code:)", text, re.DOTALL)
    if not m:
        fail(f"could not parse stdout from {out_path}")
    return m.group(1)


def find_numbers(text: str) -> list[float]:
    """Extract all numbers (int or float) from text."""
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", text)]


def find_first_number(text: str, pattern: str) -> float | None:
    """Find the first number appearing after a regex pattern.

    Two-pass strategy:
    1. Prefer a number that appears after a colon on the same line
       (e.g. "Average infectious (over 365 days): 69.73" → 69.73).
       Handles comma-formatted numbers like "1,877".
    2. Fall back to the first digit run after the keyword match.

    Wraps the pattern in a non-capturing group so alternations (a|b) work
    correctly when a number capture is appended.
    """
    # Pass 1 — post-colon number on same line, comma-aware
    m = re.search(
        r"(?:" + pattern + r")[^:\n]*:\s*(-?\d[\d,]*(?:\.\d+)?(?:[eE][+-]?\d+)?)",
        text, re.IGNORECASE,
    )
    if m:
        return float(m.group(1).replace(",", ""))
    # Pass 2 — fallback: first digit run after keyword (original behaviour)
    m = re.search(r"(?:" + pattern + r")[^\d\-]*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", text, re.IGNORECASE)
    return float(m.group(1)) if m else None


def strip_progress_bars(text: str) -> str:
    """Remove tqdm-style progress bar lines to avoid matching '100%' etc."""
    return re.sub(r"\|[█ ]+\|.*\n?", "", text)


def png_exists(stdout: str, cwd: Path | None = None) -> tuple[bool, str]:
    """Check that a .png path mentioned in stdout exists on disk."""
    paths = re.findall(r"[\w./\-]+\.png", stdout)
    if not paths:
        return False, "no .png path found in output"
    for p in paths:
        path = Path(p)
        if not path.is_absolute() and cwd:
            path = cwd / p
        if path.exists():
            return True, str(path)
    return False, f"png path(s) not found on disk: {paths}"


def attempt_cwd_for(out_path: str) -> Path:
    """Return the working directory associated with a validator `.out` path.

    Prefer the per-attempt subdirectory used by the parallel runner:
    ``<out_dir>/<stem>/``. If that directory does not exist, fall back to the
    `.out` file's parent directory, which matches runners that execute the
    generated script directly in ``<out_dir>/`` and write CSV / PNG outputs
    next to the `.out` file.
    """
    p = Path(out_path)
    attempt_dir = p.parent / p.stem
    return attempt_dir if attempt_dir.exists() else p.parent


def ok(msg: str) -> None:
    print(f"OK: {msg}")
    sys.exit(0)


def fail(msg: str) -> None:
    print(f"INVALID: {msg}")
    sys.exit(1)
