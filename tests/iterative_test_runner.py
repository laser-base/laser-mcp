"""
iterative_test_runner.py — run prompts with error-feedback retries.

For each prompt:
  1. Call generate_code -> run -> validate
  2. If it fails, feed the error back to generate_code and retry
  3. Track iteration count and error type at each attempt
  4. Report final status and error progression

Usage:
    python3.11 iterative_test_runner.py [--server URL] [--python PATH] [--max-iter N] [--out-dir DIR]
                                        [--prompts p01,p02,...] [--label LABEL]

Defaults:
    --server   http://localhost:9766/mcp
    --python   /usr/bin/python3.11
    --max-iter 3
    --out-dir  prompt_test_suite_measles/output/iterative_TIMESTAMP/
    --prompts  all 20 prompts
    --label    (no label prefix in output)
"""

import argparse
import asyncio
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

_DEFAULT_SUITE = Path(__file__).parent / "prompt_test_suite_measles"
N_PROMPTS = 21  # generic suite adds p21 (births net-growth regression); core/measles have p01-p20 and the absent p21 is skipped


def _same_major(a: str, b: str) -> bool:
    """Return True if two semver-ish strings share a major version.

    Used to relax the docs/install version-mismatch check: by semver,
    patch and minor bumps are backward-compatible, so a 1.0.1 server
    against a 1.0.2 install should warn-and-proceed, not abort.
    Unparseable inputs return False (treated as "different" → strict).
    """
    try:
        return int(a.split(".")[0]) == int(b.split(".")[0])
    except (ValueError, AttributeError, IndexError):
        return False


# ── code extraction (same as run_prompt.py) ─────────────────────────────────

def extract_code(text: str) -> str:
    match = re.search(r"```python(.*?)```", text, re.S)
    if match:
        return match.group(1).strip()
    match = re.search(r"```(.*?)```", text, re.S)
    if match:
        return match.group(1).strip()
    text = text.strip()
    if text.startswith("python\n"):
        text = text[len("python\n"):]
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return text


# ── error classification ─────────────────────────────────────────────────────

def classify_error(stderr: str, stdout: str, returncode: int) -> str:
    """Return a short error-type label for the last traceback line."""
    if returncode == 0:
        return "ok"
    text = stderr + stdout
    # Walk lines in reverse, find the last exception line
    for line in reversed(text.splitlines()):
        line = line.strip()
        if not line:
            continue
        # Exception: message pattern
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning|Group))[:\s]", line)
        if m:
            return m.group(1)
        # polars exception namespaced
        m = re.match(r"^polars\.exceptions\.(\w+)[:\s]", line)
        if m:
            return f"polars.{m.group(1)}"
        # RuntimeError / SyntaxError with detail
        m = re.match(r"^(RuntimeError|SyntaxError|ValueError|TypeError|AttributeError|ImportError|KeyError|IndexError|OSError)[:\s]", line)
        if m:
            return m.group(1)
    return "UnknownError"


def last_n_stderr_lines(stderr: str, n: int = 20) -> str:
    lines = stderr.strip().splitlines()
    return "\n".join(lines[-n:])


# ── validation ───────────────────────────────────────────────────────────────

def validate(label: str, out_path: Path, python: str, validation_dir: Path | None = None) -> tuple[bool, str]:
    """Run the per-prompt check script. Returns (passed, message)."""
    vdir = validation_dir or (_DEFAULT_SUITE / "validation")
    check_script = vdir / f"{label}_check.py"
    if not check_script.exists():
        return True, "NO_CHECK"
    if not out_path.exists():
        return False, "WRONG: .out file missing"
    result = subprocess.run(
        [python, str(check_script), str(out_path)],
        capture_output=True, text=True,
    )
    msg = (result.stdout or result.stderr or "").strip().splitlines()
    first_line = msg[0] if msg else "(no output)"
    return result.returncode == 0, first_line


# ── single attempt ───────────────────────────────────────────────────────────

async def one_attempt(
    session: ClientSession,
    prompt: str,
    out_dir: Path,
    python: str,
    label: str,
    attempt: int,
    validation_dir: Path | None = None,
) -> dict:
    """
    Call generate_code, run the result, validate, return attempt record:
      {attempt, code_path, out_path, returncode, stderr, stdout,
       error_type, validated_pass, validation_msg}
    """
    gen_result = await session.call_tool("generate_code", {"prompt": prompt})

    if gen_result.structuredContent is None:
        error_text = gen_result.content[0].text if gen_result.content else "server error"
        return {
            "attempt": attempt, "code_path": None, "out_path": None,
            "returncode": -1, "stderr": error_text, "stdout": "",
            "error_type": "MCPError", "validated_pass": False,
            "validation_msg": "MCP call failed",
        }

    code_raw = gen_result.structuredContent.get("code", "")
    code = extract_code(code_raw)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S%f")
    stem = f"{label}_iter{attempt}_{ts}"
    code_path = out_dir / f"{stem}.py"
    out_path  = out_dir / f"{stem}.out"

    code_path.write_text(code)

    try:
        run_result = subprocess.run(
            [python, str(code_path.resolve())],
            capture_output=True, text=True, timeout=180,
            cwd=str(out_dir.resolve()),
        )
        stdout, stderr, returncode = run_result.stdout, run_result.stderr, run_result.returncode
    except subprocess.TimeoutExpired as e:
        stdout = (e.stdout or b"").decode(errors="replace")
        stderr = (e.stderr or b"").decode(errors="replace") + "\nTimeoutExpired: script ran >180s"
        returncode = -1

    combined = ""
    if stdout:
        combined += "=== stdout ===\n" + stdout
    if stderr:
        combined += "=== stderr ===\n" + stderr
    combined += f"\n=== exit code: {returncode} ===\n"
    out_path.write_text(combined)

    error_type = classify_error(stderr, stdout, returncode)

    validated_pass = False
    validation_msg = ""
    if returncode == 0:
        validated_pass, validation_msg = validate(label, out_path, python, validation_dir)
        if not validated_pass:
            error_type = f"WRONG: {validation_msg}"

    return {
        "attempt": attempt,
        "code_path": code_path,
        "out_path": out_path,
        "returncode": returncode,
        "stderr": stderr,
        "stdout": stdout,
        "error_type": error_type,
        "validated_pass": validated_pass,
        "validation_msg": validation_msg,
    }


# ── build retry prompt ────────────────────────────────────────────────────────

def build_retry_prompt(original_prompt: str, code: str, stderr: str, stdout: str, returncode: int, validation_msg: str = "") -> str:
    err_snippet = last_n_stderr_lines(stderr, 30)
    stdout_snippet = stdout.strip()[-500:] if stdout.strip() else ""

    parts = [
        original_prompt,
        "",
        "--- Previous attempt failed ---",
        "",
        "Here is the code that was generated:",
        "```python",
        code,
        "```",
        "",
    ]
    if returncode != 0:
        parts += [
            "It raised the following error when executed:",
            "```",
            err_snippet,
            "```",
        ]
    else:
        parts += [
            "The code ran but produced incorrect output.",
            "Validator feedback:",
            "```",
            validation_msg or err_snippet or stdout_snippet,
            "```",
        ]
    parts += [
        "",
        "Please fix the code. Return a complete, runnable Python script with no clarifying questions.",
    ]
    return "\n".join(parts)


# ── per-prompt driver ─────────────────────────────────────────────────────────

async def run_prompt_iteratively(
    session: ClientSession,
    label: str,
    original_prompt: str,
    out_dir: Path,
    python: str,
    max_iter: int,
    validation_dir: Path | None = None,
) -> dict:
    """
    Attempt the prompt up to max_iter times, feeding errors back each time.
    Returns a summary dict.
    """
    attempts = []
    prompt = original_prompt

    for attempt in range(1, max_iter + 1):
        print(f"  [{label}] attempt {attempt}/{max_iter}...", flush=True)
        rec = await one_attempt(session, prompt, out_dir, python, label, attempt, validation_dir)
        attempts.append(rec)

        if rec["validated_pass"]:
            print(f"  [{label}] ✅ PASS on attempt {attempt}", flush=True)
            break

        if attempt < max_iter:
            # Build retry prompt from error
            code_text = rec["code_path"].read_text() if rec["code_path"] else ""
            prompt = build_retry_prompt(
                original_prompt, code_text, rec["stderr"], rec["stdout"], rec["returncode"],
                validation_msg=rec.get("validation_msg", ""),
            )
            print(f"  [{label}] ❌ {rec['error_type']} — retrying...", flush=True)
        else:
            print(f"  [{label}] ❌ gave up after {max_iter} attempts", flush=True)

    final = attempts[-1]
    return {
        "label": label,
        "passed": final["validated_pass"],
        "attempts_taken": len(attempts),
        "passed_on_attempt": len(attempts) if final["validated_pass"] else None,
        "error_sequence": [r["error_type"] for r in attempts],
        "final_validation_msg": final["validation_msg"],
    }


# ── main ──────────────────────────────────────────────────────────────────────

async def main_async(args):
    suite_dir = Path(args.suite_dir) if args.suite_dir else _DEFAULT_SUITE
    prompts_dir = suite_dir / "prompts"
    validation_dir = suite_dir / "validation"

    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_dir = Path(args.out_dir) if args.out_dir else suite_dir / "output" / f"iterative_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Filter to requested prompts (default: all)
    requested = None
    if args.prompts:
        requested = {p.strip().lower() for p in args.prompts.split(",")}

    prompt_labels = []
    for i in range(1, N_PROMPTS + 1):
        label = f"p{i:02d}"
        if requested and label not in requested:
            continue
        p = prompts_dir / f"{label}_prompt.txt"
        if p.exists():
            prompt_labels.append((label, p.read_text().strip()))

    phase = f"[{args.label}] " if args.label else ""
    print(f"\n{phase}Iterative test run — {len(prompt_labels)} prompts, max {args.max_iter} attempts each")
    print(f"Server:  {args.server}")
    print(f"Output:  {out_dir}")
    print(f"Python:  {args.python}")
    print()

    results = []

    async with streamablehttp_client(args.server) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # ── version check ─────────────────────────────────────────────
            try:
                vi = await session.call_tool("version_info", {})
                info = vi.structuredContent or {}
                docs_ver = info.get("laser_core_docs_version", "unknown")
                measles_docs_ver = info.get("laser_measles_docs_version", "unknown")
                try:
                    import importlib.metadata
                    local_ver = importlib.metadata.version("laser-core")
                except Exception:
                    local_ver = "unknown"
                print(f"Server docs laser-core: {docs_ver}")
                print(f"Local install laser-core: {local_ver}")
                if measles_docs_ver != "unknown":
                    print(f"Server docs laser-measles: {measles_docs_ver}")
                if docs_ver != "unknown" and local_ver != "unknown" and docs_ver != local_ver:
                    print(f"\n⚠️  VERSION MISMATCH: server docs={docs_ver}, local install={local_ver}")
                    if _same_major(docs_ver, local_ver):
                        # Patch/minor mismatch — backward-compatible by semver; warn and proceed.
                        print("   Same major version — proceeding (semver promises backward compatibility).")
                    else:
                        # Major version differs — API may have broken.
                        print("   Major version differs — generated code is likely to use the wrong API.")
                        print("   Re-ingest the docs at the matching version.")
                        if not args.force:
                            print("   Use --force to run anyway.")
                            return 2
                print()
            except Exception as e:
                print(f"Warning: could not check version_info: {e}\n")

            for label, prompt in prompt_labels:
                print(f"\n{'─'*50}")
                print(f"{label}: {prompt[:100]}{'...' if len(prompt) > 100 else ''}")
                t0 = time.time()
                summary = await run_prompt_iteratively(
                    session, label, prompt, out_dir, args.python, args.max_iter,
                    validation_dir=validation_dir,
                )
                summary["elapsed_s"] = round(time.time() - t0, 1)
                results.append(summary)

    # ── final report ─────────────────────────────────────────────────────────
    print(f"\n\n{'═'*70}")
    print("ITERATIVE TEST REPORT")
    print(f"{'═'*70}")
    print(f"{'Prompt':<8} {'Result':<8} {'Attempts':<10} {'Error sequence'}")
    print(f"{'─'*70}")

    passed_first  = [r for r in results if r["passed"] and r["passed_on_attempt"] == 1]
    passed_retry  = [r for r in results if r["passed"] and r["passed_on_attempt"] and r["passed_on_attempt"] > 1]
    never_passed  = [r for r in results if not r["passed"]]

    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        attempt_str = f"{r['passed_on_attempt']}/{args.max_iter}" if r["passed"] else f"-/{args.max_iter}"
        err_seq = " → ".join(r["error_sequence"]) if not r["passed"] else " → ".join(r["error_sequence"][:-1] + ["✅"])
        print(f"{r['label']:<8} {status:<8} {attempt_str:<10} {err_seq}")

    print(f"\n{'─'*70}")
    print(f"Pass on attempt 1:  {len(passed_first):>3} / {len(results)}")
    print(f"Pass after retry:   {len(passed_retry):>3} / {len(results)}")
    print(f"Never passed:       {len(never_passed):>3} / {len(results)}")
    print(f"Total passed:       {len(passed_first)+len(passed_retry):>3} / {len(results)}")

    if never_passed:
        print(f"\nPersistent failures:")
        for r in never_passed:
            print(f"  {r['label']}: {' → '.join(r['error_sequence'])}")

    # Error-type frequency
    all_errors = []
    for r in results:
        seq = r["error_sequence"]
        # Only count errors on non-final attempts (i.e., errors we had to recover from)
        # plus the final error if still failing
        for i, e in enumerate(seq):
            is_final = i == len(seq) - 1
            if not is_final or not r["passed"]:
                all_errors.append(e)

    from collections import Counter
    error_counts = Counter(e for e in all_errors if e != "ok")
    if error_counts:
        print(f"\nError types encountered (excluding final passing attempt):")
        for err, cnt in error_counts.most_common():
            print(f"  {cnt:>3}×  {err}")

    # Write machine-readable summary
    import json
    summary_path = out_dir / "iterative_summary.json"
    summary_path.write_text(json.dumps(results, indent=2))
    print(f"\nFull summary: {summary_path}")
    print(f"Output dir:   {out_dir}")
    # Print machine-readable totals for wrapper scripts
    print(f"__TOTALS__ passed={len(passed_first)+len(passed_retry)} total={len(results)} never={len(never_passed)}")

    return 0 if not never_passed else 1


def main():
    parser = argparse.ArgumentParser(description="Iterative prompt test runner with error-feedback retries")
    parser.add_argument("--server", default="http://localhost:9766/mcp")
    parser.add_argument("--python", default="/usr/bin/python3.11")
    parser.add_argument("--max-iter", type=int, default=3)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--suite-dir", default=None,
                        help="Root of prompt suite (contains prompts/ and validation/). "
                             "Defaults to tests/prompt_test_suite_measles/")
    parser.add_argument("--prompts", default=None, help="Comma-separated list of prompts to run, e.g. p01,p02,p04")
    parser.add_argument("--label", default=None, help="Phase label shown in output (e.g. SMOKE, FULL)")
    parser.add_argument("--force", action="store_true", help="Run even if laser-core docs version mismatches local install")
    args = parser.parse_args()
    sys.exit(asyncio.run(main_async(args)))


if __name__ == "__main__":
    main()
