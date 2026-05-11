"""parallel_test_runner.py — fan out prompts concurrently over one MCP session.

Same behavior as iterative_test_runner.py (generate_code → run → validate, with
error-feedback retries), but prompts run in parallel via asyncio.gather.

Retries within a prompt remain sequential (each retry depends on the prior error).
Local script execution uses asyncio.create_subprocess_exec so it doesn't block
the event loop; concurrency is bounded by --subprocess-cap so 20 simultaneous
laser-measles runs don't thrash the client.

Usage:
    python3.11 parallel_test_runner.py [--server URL] [--python PATH] [--max-iter N]
        [--out-dir DIR] [--prompts p01,p02,...] [--label LABEL]
        [--parallel N] [--subprocess-cap N]

Defaults match iterative_test_runner.py, plus:
    --parallel        20   (max prompts in flight at once)
    --subprocess-cap  8    (max local python3.11 processes at once)
"""

import argparse
import asyncio
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

_DEFAULT_SUITE = Path(__file__).parent / "prompt_test_suite"
N_PROMPTS = 20
SUBPROC_TIMEOUT_S = 180


# ── code extraction / error classification (unchanged from iterative) ────────

def extract_code(text: str) -> str:
    m = re.search(r"```python(.*?)```", text, re.S)
    if m:
        return m.group(1).strip()
    m = re.search(r"```(.*?)```", text, re.S)
    if m:
        return m.group(1).strip()
    text = text.strip()
    if text.startswith("python\n"):
        text = text[len("python\n"):]
    return (text.replace("‘", "'").replace("’", "'")
                .replace("“", '"').replace("”", '"'))


def classify_error(stderr: str, stdout: str, returncode: int) -> str:
    if returncode == 0:
        return "ok"
    text = stderr + stdout
    for line in reversed(text.splitlines()):
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning|Group))[:\s]", line)
        if m:
            return m.group(1)
        m = re.match(r"^polars\.exceptions\.(\w+)[:\s]", line)
        if m:
            return f"polars.{m.group(1)}"
    return "UnknownError"


def last_n_stderr_lines(stderr: str, n: int = 20) -> str:
    return "\n".join(stderr.strip().splitlines()[-n:])


def build_retry_prompt(original_prompt, code, stderr, stdout, returncode, validation_msg=""):
    err = last_n_stderr_lines(stderr, 30)
    parts = [original_prompt, "", "--- Previous attempt failed ---", "",
             "Here is the code that was generated:", "```python", code, "```", ""]
    if returncode != 0:
        parts += ["It raised the following error when executed:", "```", err, "```"]
    else:
        parts += ["The code ran but produced incorrect output.",
                  "Validator feedback:", "```",
                  validation_msg or err or stdout.strip()[-500:], "```"]
    parts += ["", "Please fix the code. Return a complete, runnable Python script with no clarifying questions."]
    return "\n".join(parts)


# ── async helpers ────────────────────────────────────────────────────────────

async def run_subprocess(python: str, code_path: Path, cwd: Path):
    """Async subprocess runner with timeout. Returns (stdout, stderr, returncode)."""
    proc = await asyncio.create_subprocess_exec(
        python, str(code_path.resolve()),
        cwd=str(cwd.resolve()),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=SUBPROC_TIMEOUT_S)
        return stdout_b.decode(errors="replace"), stderr_b.decode(errors="replace"), proc.returncode
    except asyncio.TimeoutError:
        proc.kill()
        try:
            await proc.wait()
        except Exception:
            pass
        return "", f"TimeoutExpired: script ran >{SUBPROC_TIMEOUT_S}s", -1


async def validate(label: str, out_path: Path, python: str, validation_dir: Path):
    check = validation_dir / f"{label}_check.py"
    if not check.exists():
        return True, "NO_CHECK"
    if not out_path.exists():
        return False, "WRONG: .out file missing"
    proc = await asyncio.create_subprocess_exec(
        python, str(check), str(out_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_b, stderr_b = await proc.communicate()
    msg = ((stdout_b.decode(errors="replace") or stderr_b.decode(errors="replace")).strip().splitlines())
    return proc.returncode == 0, (msg[0] if msg else "(no output)")


async def one_attempt(session, prompt, out_dir, python, label, attempt,
                      validation_dir, subproc_sem, mcp_sem):
    async with mcp_sem:
        gen_result = await session.call_tool("generate_code", {"prompt": prompt})

    if gen_result.structuredContent is None:
        error_text = gen_result.content[0].text if gen_result.content else "server error"
        return {"attempt": attempt, "code_path": None, "out_path": None,
                "returncode": -1, "stderr": error_text, "stdout": "",
                "error_type": "MCPError", "validated_pass": False,
                "validation_msg": "MCP call failed"}

    code_raw = gen_result.structuredContent.get("code", "")
    code = extract_code(code_raw)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S%f")
    stem = f"{label}_iter{attempt}_{ts}"
    code_path = out_dir / f"{stem}.py"
    out_path = out_dir / f"{stem}.out"
    code_path.write_text(code)

    async with subproc_sem:
        stdout, stderr, returncode = await run_subprocess(python, code_path, out_dir)

    combined = ""
    if stdout:
        combined += "=== stdout ===\n" + stdout
    if stderr:
        combined += "=== stderr ===\n" + stderr
    combined += f"\n=== exit code: {returncode} ===\n"
    out_path.write_text(combined)

    error_type = classify_error(stderr, stdout, returncode)
    validated_pass, validation_msg = False, ""
    if returncode == 0:
        async with subproc_sem:
            validated_pass, validation_msg = await validate(label, out_path, python, validation_dir)
        if not validated_pass:
            error_type = f"WRONG: {validation_msg}"

    return {"attempt": attempt, "code_path": code_path, "out_path": out_path,
            "returncode": returncode, "stderr": stderr, "stdout": stdout,
            "error_type": error_type, "validated_pass": validated_pass,
            "validation_msg": validation_msg}


async def run_prompt_iteratively(session, label, original_prompt, out_dir, python,
                                 max_iter, validation_dir, subproc_sem, mcp_sem):
    attempts = []
    prompt = original_prompt
    t0 = time.time()
    print(f"  [{label}] start", flush=True)

    for attempt in range(1, max_iter + 1):
        rec = await one_attempt(session, prompt, out_dir, python, label, attempt,
                                validation_dir, subproc_sem, mcp_sem)
        attempts.append(rec)
        if rec["validated_pass"]:
            print(f"  [{label}] PASS on attempt {attempt}  ({time.time()-t0:.1f}s)", flush=True)
            break
        if attempt < max_iter:
            code_text = rec["code_path"].read_text() if rec["code_path"] else ""
            prompt = build_retry_prompt(original_prompt, code_text,
                                        rec["stderr"], rec["stdout"], rec["returncode"],
                                        validation_msg=rec.get("validation_msg", ""))
            print(f"  [{label}] attempt {attempt} FAIL: {rec['error_type']} — retrying", flush=True)
        else:
            print(f"  [{label}] gave up after {max_iter} attempts  ({time.time()-t0:.1f}s)", flush=True)

    final = attempts[-1]
    return {"label": label,
            "passed": final["validated_pass"],
            "attempts_taken": len(attempts),
            "passed_on_attempt": len(attempts) if final["validated_pass"] else None,
            "error_sequence": [r["error_type"] for r in attempts],
            "final_validation_msg": final["validation_msg"],
            "elapsed_s": round(time.time() - t0, 1)}


# ── main ─────────────────────────────────────────────────────────────────────

async def main_async(args):
    suite_dir = Path(args.suite_dir) if args.suite_dir else _DEFAULT_SUITE
    prompts_dir = suite_dir / "prompts"
    validation_dir = suite_dir / "validation"

    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_dir = Path(args.out_dir) if args.out_dir else suite_dir / "output" / f"parallel_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    requested = {p.strip().lower() for p in args.prompts.split(",")} if args.prompts else None
    prompt_labels = []
    for i in range(1, N_PROMPTS + 1):
        label = f"p{i:02d}"
        if requested and label not in requested:
            continue
        p = prompts_dir / f"{label}_prompt.txt"
        if p.exists():
            prompt_labels.append((label, p.read_text().strip()))

    phase = f"[{args.label}] " if args.label else ""
    print(f"\n{phase}Parallel test run — {len(prompt_labels)} prompts, "
          f"max {args.max_iter} attempts each, {args.parallel}-way fanout, "
          f"subprocess cap {args.subprocess_cap}")
    print(f"Server:  {args.server}")
    print(f"Output:  {out_dir}")
    print(f"Python:  {args.python}\n")

    mcp_sem = asyncio.Semaphore(args.parallel)
    subproc_sem = asyncio.Semaphore(args.subprocess_cap)

    t_suite = time.time()

    async with streamablehttp_client(args.server) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            try:
                vi = await session.call_tool("version_info", {})
                info = vi.structuredContent or {}
                print(f"Server docs laser-core:    {info.get('laser_core_docs_version', 'unknown')}")
                print(f"Server docs laser-measles: {info.get('laser_measles_docs_version', 'unknown')}\n")
            except Exception as e:
                print(f"Warning: version_info failed: {e}\n")

            tasks = [run_prompt_iteratively(session, label, prompt, out_dir, args.python,
                                            args.max_iter, validation_dir, subproc_sem, mcp_sem)
                     for label, prompt in prompt_labels]
            results = await asyncio.gather(*tasks)

    wallclock = time.time() - t_suite
    results.sort(key=lambda r: r["label"])

    # ── report ───────────────────────────────────────────────────────────────
    print(f"\n\n{'═'*70}\nPARALLEL TEST REPORT  (wall-clock: {wallclock:.1f}s = {wallclock/60:.1f} min)\n{'═'*70}")
    print(f"{'Prompt':<8} {'Result':<8} {'Attempts':<10} {'Elapsed':<10} Error sequence")
    print(f"{'─'*70}")
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        attempt_str = f"{r['passed_on_attempt']}/{args.max_iter}" if r["passed"] else f"-/{args.max_iter}"
        err_seq = " → ".join(r["error_sequence"][:-1] + ["OK"]) if r["passed"] else " → ".join(r["error_sequence"])
        print(f"{r['label']:<8} {status:<8} {attempt_str:<10} {r['elapsed_s']:<10} {err_seq}")

    passed_first = [r for r in results if r["passed"] and r["passed_on_attempt"] == 1]
    passed_retry = [r for r in results if r["passed"] and r["passed_on_attempt"] and r["passed_on_attempt"] > 1]
    never_passed = [r for r in results if not r["passed"]]
    sum_elapsed = sum(r["elapsed_s"] for r in results)
    speedup = sum_elapsed / wallclock if wallclock else 0

    print(f"\n{'─'*70}")
    print(f"Pass on attempt 1:  {len(passed_first):>3} / {len(results)}")
    print(f"Pass after retry:   {len(passed_retry):>3} / {len(results)}")
    print(f"Never passed:       {len(never_passed):>3} / {len(results)}")
    print(f"Wall-clock:         {wallclock:.1f} s   ({wallclock/60:.1f} min)")
    print(f"Sum of per-prompt:  {sum_elapsed:.1f} s   ({sum_elapsed/60:.1f} min)")
    print(f"Observed speedup:   {speedup:.1f}x  vs serial")

    summary_path = out_dir / "iterative_summary.json"
    summary_path.write_text(json.dumps(results, indent=2))
    print(f"\nFull summary: {summary_path}")
    print(f"__TOTALS__ passed={len(passed_first)+len(passed_retry)} total={len(results)} "
          f"never={len(never_passed)} wallclock_s={wallclock:.1f} speedup={speedup:.2f}")
    return 0 if not never_passed else 1


def main():
    parser = argparse.ArgumentParser(description="Parallel prompt test runner (async fanout)")
    parser.add_argument("--server", default="http://localhost:9766/mcp")
    parser.add_argument("--python", default="/usr/bin/python3.11")
    parser.add_argument("--max-iter", type=int, default=3)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--suite-dir", default=None)
    parser.add_argument("--prompts", default=None,
                        help="Comma-separated list, e.g. p01,p02,p04")
    parser.add_argument("--label", default=None)
    parser.add_argument("--parallel", type=int, default=10,
                        help="Max prompts in flight at once (default: 10)")
    parser.add_argument("--subprocess-cap", type=int, default=8,
                        help="Max concurrent local python3.11 processes (default: 8)")
    args = parser.parse_args()
    sys.exit(asyncio.run(main_async(args)))


if __name__ == "__main__":
    main()
