#!/usr/bin/env python3
"""Standalone static-check runner for the jenner-init-mcp smoke suite.

Init prompts generate Python that hits laser-init HTTP microservices. Because
those services usually are not running in CI, `parallel_test_runner.py`'s
built-in validator (which requires `returncode == 0`) never fires for this
suite. This script instead runs each `validation/pNN_check.py` against the
GENERATED CODE FILE regardless of whether execution succeeded.

Usage
-----
    # Auto-discover the most recent output dir (tests/prompt_test_suite_init/output/*)
    python3 tests/prompt_test_suite_init/run_static_checks.py

    # Point at a specific output dir
    python3 tests/prompt_test_suite_init/run_static_checks.py \\
        --output-dir tests/prompt_test_suite_init/output/parallel_2026-07-14_16-30-12

    # Run against arbitrary .py files (useful for ad-hoc / unit-test-style checks)
    python3 tests/prompt_test_suite_init/run_static_checks.py \\
        --code p01=/tmp/handcrafted_p01.py p03=/tmp/handcrafted_p03.py

Exit code is 0 if every check that ran returned OK, 1 otherwise.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

SUITE_DIR = Path(__file__).parent
VALIDATION_DIR = SUITE_DIR / "validation"
OUTPUT_ROOT = SUITE_DIR / "output"


def latest_output_dir() -> Path | None:
    """Return the most recently modified subdirectory under output/."""
    if not OUTPUT_ROOT.exists():
        return None
    subs = [d for d in OUTPUT_ROOT.iterdir() if d.is_dir()]
    return max(subs, key=lambda d: d.stat().st_mtime) if subs else None


def latest_attempt_for(label: str, out_dir: Path) -> Path | None:
    """Find the most recent `<label>_iter<N>_<ts>.py` file in out_dir.

    parallel_test_runner uses `%Y%m%d_%H%M%S%f` for the timestamp, which
    contains an internal underscore, so the stem looks like
    ``p01_iter1_20260714_204058566556``.
    """
    pattern = re.compile(rf"^{re.escape(label)}_iter\d+_[\d_]+\.py$")
    candidates = [p for p in out_dir.iterdir() if p.is_file() and pattern.match(p.name)]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def discover_labels() -> list[str]:
    """Return the sorted list of pNN labels that have a corresponding check."""
    labels = []
    for check in sorted(VALIDATION_DIR.glob("p*_check.py")):
        m = re.match(r"^(p\d+)_check\.py$", check.name)
        if m:
            labels.append(m.group(1))
    return labels


def run_check(label: str, code_path: Path) -> tuple[bool, str]:
    """Invoke pNN_check.py with the .py path. Return (passed, msg)."""
    check = VALIDATION_DIR / f"{label}_check.py"
    if not check.exists():
        return False, f"no validator at {check}"
    proc = subprocess.run(
        [sys.executable, str(check), str(code_path)],
        capture_output=True, text=True,
    )
    msg = (proc.stdout or proc.stderr).strip().splitlines()
    return proc.returncode == 0, (msg[0] if msg else "(no output)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="Runner output dir with pNN_iter*_*.py files")
    parser.add_argument("--code", nargs="+", default=[],
                        help="Explicit label=path pairs (bypasses --output-dir discovery)")
    args = parser.parse_args()

    labels = discover_labels()
    if not labels:
        print(f"No validators found under {VALIDATION_DIR}")
        return 1

    explicit = {}
    for spec in args.code:
        if "=" not in spec:
            print(f"--code spec must be label=path, got {spec!r}")
            return 2
        k, v = spec.split("=", 1)
        explicit[k.strip()] = Path(v.strip())

    if explicit:
        source = "explicit --code paths"
        code_paths = {lbl: explicit.get(lbl) for lbl in labels}
    else:
        out_dir = args.output_dir or latest_output_dir()
        if not out_dir or not out_dir.exists():
            print("No output dir found. Run `make test-init` first, or pass --output-dir.")
            return 1
        source = str(out_dir)
        code_paths = {lbl: latest_attempt_for(lbl, out_dir) for lbl in labels}

    print(f"Static checks for jenner-init-mcp")
    print(f"Source: {source}")
    print(f"Checks: {', '.join(labels)}")
    print("-" * 78)

    passed = failed = missing = 0
    for lbl in labels:
        code_path = code_paths.get(lbl)
        if code_path is None or not code_path.exists():
            print(f"  {lbl}  MISSING   (no generated .py file found)")
            missing += 1
            continue
        ok, msg = run_check(lbl, code_path)
        tag = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"  {lbl}  {tag:8s} {msg}")

    print("-" * 78)
    print(f"Summary: {passed} passed, {failed} failed, {missing} missing "
          f"({len(labels)} total)")
    return 0 if failed == 0 and missing == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
