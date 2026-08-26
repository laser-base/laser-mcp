"""Drive the LASER Agent over the 21-prompt generic suite and score it.

For each prompt: run the agent to generate code, execute that code in an isolated per-attempt
directory, then run the suite's own ``pXX_check.py`` validator against the captured output.
On failure it retries (feeding the execution error / validator feedback back to the agent) up
to ``--max-attempts``, mirroring the existing MCP suite runner — but pointing at the agent's
LangGraph workflow instead of the MCP ``generate_code`` tool.

Reuses the suite in place via ``validation.prompt_suite`` (discovery + the real validators).

Usage:
    python -m laser_agent.eval [--prompts p01,p04] [--max-attempts 3] [--parallel 4]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from laser_agent.graph.workflow import run_agent
from laser_agent.retrieval.debug import build_retrieval_debug
from laser_agent.validation.prompt_suite import PromptCase, discover_cases, validate_out_file

SUBPROC_TIMEOUT_S = 180

# Serialize prints so interleaved start/finish lines from worker threads stay readable.
_print_lock = threading.Lock()


def _log(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


def _default_out_root() -> Path:
    # src/laser_agent/eval.py -> parents[2] == laser-agent/
    return Path(__file__).resolve().parents[2] / "tests" / "evals" / "output"


def _retry_prompt(original: str, code: str, stdout: str, stderr: str, rc: int, validator_msg: str) -> str:
    parts = [original, "", "--- Previous attempt failed ---", "", "Generated code:", "```python", code, "```", ""]
    if rc != 0:
        tail = "\n".join((stderr or "").strip().splitlines()[-30:])
        parts += ["It raised this error when executed:", "```", tail, "```"]
    else:
        parts += ["The code ran but the output was invalid.", "Validator feedback:", "```", validator_msg or stdout[-500:], "```"]
    parts += ["", "Return a corrected, complete, runnable Python script — no clarifying questions."]
    return "\n".join(parts)


def _run_script(python: str, code_path: Path, cwd: Path) -> tuple[str, str, int]:
    # PYTHONUTF8=1: generated code often contains unicode; default cp1252 crashes on Windows.
    env = {**os.environ, "PYTHONUTF8": "1"}
    try:
        proc = subprocess.run(
            [python, str(code_path)], cwd=str(cwd),
            capture_output=True, text=True, timeout=SUBPROC_TIMEOUT_S, env=env,
        )
        return proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        return (exc.stdout or ""), (exc.stderr or "") + f"\nTimeoutExpired: >{SUBPROC_TIMEOUT_S}s", -1


def _err_summary(stderr: str, rc: int) -> str:
    for line in reversed((stderr or "").strip().splitlines()):
        if line.strip():
            return line.strip()[:120]
    return f"exit code {rc}"


def evaluate_case(case: PromptCase, out_dir: Path, python: str, max_attempts: int) -> dict:
    prompt = case.prompt
    history: list[dict] = []
    for attempt in range(1, max_attempts + 1):
        _log(f"  → {case.label} attempt {attempt}/{max_attempts} …")
        state = run_agent(prompt)
        code = state.generated_code or ""
        stem = f"{case.label}_iter{attempt}"
        code_path = out_dir / f"{stem}.py"
        out_path = out_dir / f"{stem}.out"
        attempt_cwd = out_dir / stem
        attempt_cwd.mkdir(parents=True, exist_ok=True)
        code_path.write_text(code, encoding="utf-8")
        # Retrieval-debug report: what context reached the model this attempt (M1 acceptance).
        (out_dir / f"{stem}.retrieval.json").write_text(
            json.dumps(build_retrieval_debug(state), indent=2), encoding="utf-8"
        )

        if not code:
            history.append({"attempt": attempt, "rc": None, "passed": False, "msg": f"no code (task_type={state.task_type})"})
            break

        stdout, stderr, rc = _run_script(python, code_path, attempt_cwd)
        # Hoist results.json so validators that key off the .out path can find it.
        rj = attempt_cwd / "results.json"
        if rj.exists():
            rj.replace(out_dir / f"{stem}.results.json")

        combined = ""
        if stdout:
            combined += "=== stdout ===\n" + stdout
        if stderr:
            combined += "=== stderr ===\n" + stderr
        combined += f"\n=== exit code: {rc} ===\n"
        out_path.write_text(combined, encoding="utf-8")

        if rc != 0:
            passed, msg = False, _err_summary(stderr, rc)
        else:
            passed, msg = validate_out_file(case, out_path, python)

        history.append({"attempt": attempt, "rc": rc, "passed": passed, "msg": msg})
        if passed:
            break
        if attempt < max_attempts:
            prompt = _retry_prompt(case.prompt, code, stdout, stderr, rc, msg)

    final = history[-1]
    return {
        "label": case.label,
        "category": case.category,
        "passed": final["passed"],
        "attempts": len(history),
        "passed_on": len(history) if final["passed"] else None,
        "msg": final["msg"],
        "history": history,
    }


def run_eval(labels: list[str] | None, max_attempts: int, parallel: int, out_dir: Path, python: str) -> dict:
    cases = discover_cases()
    if labels:
        wanted = {l.strip().lower() for l in labels}
        cases = [c for c in cases if c.label in wanted]
        missing = wanted - {c.label for c in cases}
        if missing:
            print(f"WARNING: no such prompt(s): {sorted(missing)}")
    if not cases:
        print("ERROR: no matching prompts.")
        return {"results": [], "out_dir": str(out_dir)}

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Evaluating {len(cases)} prompt(s) against the agent — max {max_attempts} attempts, "
          f"{parallel}-way parallel.\nOutput: {out_dir}\nPython (exec): {python}\n")

    t0 = time.time()
    results: list[dict] = []
    effective = min(parallel, len(cases))
    _log(f"Launching {len(cases)} prompt(s), up to {effective} running concurrently …\n")
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        futs = {pool.submit(evaluate_case, c, out_dir, python, max_attempts): c for c in cases}
        done = 0
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            done += 1
            mark = "PASS" if r["passed"] else "FAIL"
            att = f"{r['passed_on']}/{max_attempts}" if r["passed"] else f"-/{max_attempts}"
            _log(f"  [{mark}] {r['label']:<4} {att:<6} ({done}/{len(cases)} done)  {r['msg']}")

    results.sort(key=lambda r: r["label"])
    wall = time.time() - t0
    summary = _print_summary(results, wall, max_attempts)
    summary["out_dir"] = str(out_dir)
    (out_dir / "summary.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2), encoding="utf-8")
    print(f"\nFull summary: {out_dir / 'summary.json'}")
    return {"results": results, "summary": summary, "out_dir": str(out_dir)}


def _print_summary(results: list[dict], wall: float, max_attempts: int) -> dict:
    total = len(results)
    first = [r for r in results if r["passed_on"] == 1]
    retry = [r for r in results if r["passed"] and (r["passed_on"] or 0) > 1]
    never = [r for r in results if not r["passed"]]

    print(f"\n{'='*72}\nAGENT SUITE EVAL  (wall-clock: {wall:.1f}s = {wall/60:.1f} min)\n{'='*72}")
    print(f"{'Prompt':<7}{'Category':<22}{'Result':<7}{'Att.':<7}Detail")
    print("-" * 72)
    for r in results:
        att = f"{r['passed_on']}/{max_attempts}" if r["passed"] else f"-/{max_attempts}"
        print(f"{r['label']:<7}{r['category']:<22}{'PASS' if r['passed'] else 'FAIL':<7}{att:<7}{r['msg'][:40]}")

    # Per-category pass rate.
    cats: dict[str, list[dict]] = {}
    for r in results:
        cats.setdefault(r["category"], []).append(r)

    print("-" * 72)
    print(f"Pass on attempt 1: {len(first):>3} / {total}")
    print(f"Pass after retry:  {len(retry):>3} / {total}")
    print(f"Never passed:      {len(never):>3} / {total}   {sorted(r['label'] for r in never)}")
    print(f"Overall pass rate: {len(first)+len(retry)} / {total} "
          f"({100*(len(first)+len(retry))/total:.0f}%)")
    print("\nBy category:")
    for cat in sorted(cats):
        rs = cats[cat]
        p = sum(1 for r in rs if r["passed"])
        print(f"  {cat:<22} {p}/{len(rs)}")

    return {
        "total": total,
        "pass_first_attempt": len(first),
        "pass_after_retry": len(retry),
        "never_passed": len(never),
        "never_passed_labels": sorted(r["label"] for r in never),
        "pass_rate": (len(first) + len(retry)) / total if total else 0.0,
        "wall_clock_s": round(wall, 1),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the LASER Agent against the 21-prompt suite.")
    parser.add_argument("--prompts", default=None, help="Comma-separated subset, e.g. p01,p04,p11 (default: all).")
    parser.add_argument("--max-attempts", type=int, default=3, help="Retry budget per prompt (default 3).")
    parser.add_argument("--parallel", type=int, default=8,
                        help="Concurrent prompts (default 8). Lower it if heavy sims thrash CPU or you hit API rate limits.")
    parser.add_argument("--out-dir", default=None, help="Output dir (default: tests/evals/output/<timestamp>).")
    parser.add_argument("--python", default=sys.executable, help="Interpreter to EXECUTE generated code (needs laser-generic).")
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir) if args.out_dir else _default_out_root() / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    labels = args.prompts.split(",") if args.prompts else None
    result = run_eval(labels, args.max_attempts, args.parallel, out_dir, args.python)
    never = result.get("summary", {}).get("never_passed", 1)
    return 0 if never == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
