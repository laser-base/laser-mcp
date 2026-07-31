"""Shared helpers for jenner-init-mcp static validators.

Init prompts generate Python that talks to running laser-init microservices.
Because we cannot spin those services up in a stock CI environment, these
validators run against the GENERATED CODE TEXT (a `.py` file) rather than
against stdout — they check that the code embodies the right architectural
choices (webservice-first, correct endpoints, no direct downloads, etc.),
not that it executed successfully.

Each `pNN_check.py` takes a single argv[1]. Two calling conventions:

  1. Pass a `.py` file directly — treated as the generated code.
  2. Pass a `.out` file (parallel_test_runner convention) — the corresponding
     `.py` file is loaded from the same stem.

Both call `ok(msg)` on success (exit 0) or `fail(msg)` on failure (exit 1).
"""

import re
import sys
from pathlib import Path


def load_generated_code(argv_path: str) -> str:
    """Return the generated code text.

    Accepts either a `.py` path (used directly) or a `.out` path (its sibling
    `.py` is loaded). Fails loudly if the resolved `.py` file is missing.
    """
    p = Path(argv_path)
    code_path = p if p.suffix == ".py" else p.with_suffix(".py")
    if not code_path.exists():
        fail(f"generated code file not found at {code_path}")
    return code_path.read_text()


def has_any(text: str, patterns: list[str]) -> bool:
    """Return True if any regex pattern matches (case-insensitive, MULTILINE)."""
    return any(re.search(p, text, re.IGNORECASE | re.MULTILINE) for p in patterns)


def has_all(text: str, patterns: list[str]) -> bool:
    """Return True if every regex pattern matches (case-insensitive, MULTILINE)."""
    return all(re.search(p, text, re.IGNORECASE | re.MULTILINE) for p in patterns)


def missing(text: str, patterns: list[str]) -> list[str]:
    """Return the subset of patterns that do NOT match. Useful for error messages."""
    return [p for p in patterns if not re.search(p, text, re.IGNORECASE | re.MULTILINE)]


def strip_comments_and_strings(code: str) -> str:
    """Remove Python comments and string literals for keyword-in-code checks
    that shouldn't be satisfied by a docstring or a printed hint.

    Not a real parser — handles the common cases (triple-quoted docstrings,
    single-line comments, and simple single/double-quoted strings on one line).
    Sufficient for gating checks like "uses `requests.get` in actual code",
    but do NOT rely on it for security-critical parsing.
    """
    code = re.sub(r'""".*?"""', "", code, flags=re.DOTALL)
    code = re.sub(r"'''.*?'''", "", code, flags=re.DOTALL)
    code = re.sub(r"#[^\n]*", "", code)
    code = re.sub(r'"[^"\n]*"', '""', code)
    code = re.sub(r"'[^'\n]*'", "''", code)
    return code


def load_stdout(argv_path: str) -> str | None:
    """Return the stdout section from a `.out` file, or None if no `.out` exists.

    When the standalone runner (`run_static_checks.py`) invokes a check with a
    `.py` path, there is no matching `.out` file and this returns None so the
    check can skip stdout-based rules gracefully. When the parallel runner
    invokes a check with a `.out` path, this parses the runner's block layout
    (`=== stdout ===` ... `=== stderr ===` / `=== exit code:`).
    """
    p = Path(argv_path)
    out_path = p if p.suffix == ".out" else p.with_suffix(".out")
    if not out_path.exists():
        return None
    text = out_path.read_text()
    m = re.search(r"=== stdout ===(.*?)(?:=== stderr ===|=== exit code:)",
                  text, re.DOTALL)
    return m.group(1) if m else text


def exit_code(argv_path: str) -> int | None:
    """Return the exit code recorded in a `.out` file, or None if no `.out`."""
    p = Path(argv_path)
    out_path = p if p.suffix == ".out" else p.with_suffix(".out")
    if not out_path.exists():
        return None
    text = out_path.read_text()
    m = re.search(r"=== exit code:\s*(-?\d+)", text)
    return int(m.group(1)) if m else None


def find_numbers(text: str) -> list[float]:
    """Extract all numbers (int or float) from text; ignores commas as thousands separators."""
    return [float(x.replace(",", "")) for x in
            re.findall(r"-?\d[\d,]*(?:\.\d+)?(?:[eE][+-]?\d+)?", text)]


def ok(msg: str) -> None:
    print(f"OK: {msg}")
    sys.exit(0)


def fail(msg: str) -> None:
    print(f"INVALID: {msg}")
    sys.exit(1)
