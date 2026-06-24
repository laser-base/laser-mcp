"""
validate_run.py — post-run output validator for the 20-prompt test suite.

Usage:
    python3.11 validate_run.py <run-directory> [--python /path/to/python]

    e.g.  python3.11 validate_run.py prompt_test_suite_measles/output/run_2026-03-24_12-53-50/
          python3.11 validate_run.py <run-dir> --python /usr/bin/python3.11

For each p## that PASSED (exit code 0), finds the .out file referenced in the
.log, runs the corresponding validation/p##_check.py, and prints one of:

    PASS       p##   <validator OK message>
    WRONG      p##   <validator INVALID message>
    FAIL       p##   <original runtime error>   (no validation attempted)
    NO_CHECK   p##   (no validator script found)

Exits 0 if all passing prompts have valid output, 1 otherwise.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

VALIDATION_DIR = Path(__file__).parent / "prompt_test_suite_measles" / "validation"
N_PROMPTS = 21  # generic suite adds p21 (births net-growth regression); core/measles have p01-p20 and the absent p21 is skipped


def find_out_path(log_text: str) -> Path | None:
    """Extract the .out file path from a run log."""
    m = re.search(r"Output written to:\s+(\S+\.out)", log_text)
    return Path(m.group(1)) if m else None


def passed(log_text: str) -> bool:
    return "✅ PASS" in log_text


def last_error(log_text: str) -> str:
    lines = [l.strip() for l in log_text.splitlines() if l.strip()]
    errors = [l for l in lines if re.search(r"Error|error|FAIL", l)]
    return errors[-1] if errors else lines[-1] if lines else "(no output)"


def main():
    parser = argparse.ArgumentParser(description="Validate prompt test suite run outputs")
    parser.add_argument("run_dir", help="Run output directory (e.g. prompt_test_suite_measles/output/run_*/)")
    parser.add_argument("--python", default=sys.executable,
                        help="Python interpreter used to run validator scripts (default: same as this script)")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        print(f"Error: {run_dir} does not exist")
        sys.exit(1)

    python = args.python
    any_wrong = False
    # Partial-run directories only cover a subset of prompts — missing logs are expected.
    # Old layout: smoke_<ts>/  (run_dir.name starts with "smoke_")
    # New layout: suite_<ts>/smoke/ or suite_<ts>/full/  (run_dir.name in {"smoke","full"})
    is_partial = (
        run_dir.name.startswith("smoke_")
        or run_dir.name in ("smoke", "full")
        or run_dir.parent.name.startswith("suite_")
    )

    for i in range(1, N_PROMPTS + 1):
        label = f"p{i:02d}"
        log_path = run_dir / f"{label}.log"
        if not log_path.exists():
            if is_partial:
                continue  # partial runs only cover a subset — missing is expected
            print(f"{'MISSING':<10} {label}   (no log file)")
            any_wrong = True
            continue

        log_text = log_path.read_text()

        if not passed(log_text):
            err = last_error(log_text)
            print(f"{'FAIL':<10} {label}   {err}")
            continue

        out_path = find_out_path(log_text)
        check_script = VALIDATION_DIR / f"{label}_check.py"

        if not check_script.exists():
            print(f"{'NO_CHECK':<10} {label}")
            continue

        if out_path is None or not out_path.exists():
            print(f"{'WRONG':<10} {label}   .out file not found: {out_path}")
            any_wrong = True
            continue

        result = subprocess.run(
            [python, str(check_script), str(out_path)],
            capture_output=True, text=True,
        )
        msg = (result.stdout or result.stderr or "").strip().splitlines()
        first_line = msg[0] if msg else "(no output)"

        if result.returncode == 0:
            print(f"{'PASS':<10} {label}   {first_line}")
        else:
            print(f"{'WRONG':<10} {label}   {first_line}")
            any_wrong = True

    sys.exit(1 if any_wrong else 0)


if __name__ == "__main__":
    main()
