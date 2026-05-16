"""Shared helpers for prompt output validators."""

import json
import re
import sys
from pathlib import Path


def coerce_rate_list(value, field: str) -> list[float]:
    """Coerce a JSON-loaded value to a list of floats, failing loud on bad shapes.

    Validators reading ``summary.attack_rate_per_group`` and friends expect
    a list of numeric values. If results.json comes back with an unexpected
    type — a scalar, a dict, a list of strings, etc. — downstream code
    (``len(...)``, range comparisons, ``min``/``max``) raises TypeError and
    crashes the validator process instead of producing a clear INVALID line.
    Centralise the type guards here so each validator gets the same message
    on bad input.
    """
    if not isinstance(value, list):
        fail(f"{field} must be a list, got {type(value).__name__}: {value!r}")
    out: list[float] = []
    for i, v in enumerate(value):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fail(f"{field}[{i}] must be numeric, got {type(v).__name__}: {v!r}")
        out.append(float(v))
    return out


def load_results_json(out_path: str) -> dict | None:
    """Return the parsed results.json that belongs to this attempt, if any.

    Validators should prefer this over regex parsing of stdout: the schema is
    fixed by `BaseLaserModel.write_results()` in laser-measles. None means the
    generated script didn't produce one — fall back to stdout parsing.

    Looks in two places (in order):
      1. ``<stem>.results.json`` next to the .out file — a per-attempt
         snapshot taken by the runner immediately after the subprocess exits,
         to avoid races between concurrent prompts that all write to
         ``results.json`` in the shared cwd.
      2. ``results.json`` next to the .out file — legacy location, used when
         only one prompt at a time writes the file (e.g. before the runner
         snapshot landed).
    """
    p = Path(out_path)
    for candidate in (p.parent / f"{p.stem}.results.json", p.parent / "results.json"):
        if not candidate.exists():
            continue
        try:
            return json.loads(candidate.read_text())
        except json.JSONDecodeError as exc:
            fail(
                f"invalid JSON in {candidate}: {exc}. "
                "File exists but could not be parsed; "
                "check the write_results() output."
            )
    return None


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


def png_exists(stdout: str, cwd: Path | list[Path] | None = None) -> tuple[bool, str]:
    """Check that a .png path mentioned in stdout exists on disk.

    ``cwd`` can be a single Path or a list of Paths. Each is tried in order
    when resolving a relative png path. The runner now uses per-attempt
    working directories, so the script's outputs land in
    ``<out_dir>/<stem>/`` — callers typically derive that from
    ``sys.argv[1]`` and pass it as the first candidate, plus any legacy
    fallbacks (e.g. ``tests/``) as the second.
    """
    paths = re.findall(r"[\w./\-]+\.png", stdout)
    if not paths:
        return False, "no .png path found in output"
    candidates: list[Path | None] = []
    if isinstance(cwd, list):
        candidates.extend(cwd)
    else:
        candidates.append(cwd)
    for p in paths:
        path = Path(p)
        if path.is_absolute() and path.exists():
            return True, str(path)
        for c in candidates:
            if c is None:
                continue
            resolved = c / p
            if resolved.exists():
                return True, str(resolved)
    return False, f"png path(s) not found on disk: {paths}"


def attempt_cwd_for(out_path: str) -> Path:
    """Per-attempt working directory derived from the validator's `.out` arg.

    The runner creates ``<out_dir>/<stem>/`` and runs the generated script
    there, then hoists results.json back up alongside the .out file but
    leaves PNG / CSV / other outputs in the per-attempt subdir.
    """
    p = Path(out_path)
    return p.parent / p.stem


def ok(msg: str) -> None:
    print(f"OK: {msg}")
    sys.exit(0)


def fail(msg: str) -> None:
    print(f"INVALID: {msg}")
    sys.exit(1)
