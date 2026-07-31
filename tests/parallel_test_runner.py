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
    --parallel        10   (max prompts in flight at once)
    --subprocess-cap  8    (max local python3.11 processes at once)
"""

import argparse
import asyncio
import json
import os
import re
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

try:
    from rich.console import Console
    from rich.live import Live
    from rich.table import Table
    from rich.text import Text
    _HAS_RICH = True
except ImportError:
    _HAS_RICH = False

_DEFAULT_SUITE = Path(__file__).parent / "prompt_test_suite_measles"
N_PROMPTS = 21  # generic suite adds p21 (births net-growth regression); core/measles have p01-p20 and the absent p21 is skipped
SUBPROC_TIMEOUT_S = 180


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


# ── display abstraction ──────────────────────────────────────────────────────

class LogDisplay:
    """Plain-text line-by-line output (original behavior)."""

    def __init__(self, total, server, parallel, subproc_cap, max_iter):
        print(f"Server:  {server}")
        print(f"Fanout:  {parallel}  |  subprocess cap: {subproc_cap}  |  max-iter: {max_iter}\n")
        self.t0 = time.time()

    def header(self, info):
        print(f"Server docs laser-core:    {info.get('laser_core_docs_version', 'unknown')}")
        print(f"Server docs laser-measles: {info.get('laser_measles_docs_version', 'unknown')}\n")

    def prompt_start(self, label):
        print(f"  [{label}] start", flush=True)

    def attempt_fail(self, label, attempt, err):
        print(f"  [{label}] attempt {attempt} FAIL: {err} — retrying", flush=True)

    def prompt_pass(self, label, attempt, elapsed):
        print(f"  [{label}] PASS on attempt {attempt}  ({elapsed:.1f}s)", flush=True)

    def prompt_giveup(self, label, max_iter, elapsed):
        print(f"  [{label}] gave up after {max_iter} attempts  ({elapsed:.1f}s)", flush=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass


class LiveDisplay:
    """Live, color-coded table where each prompt occupies a single line."""

    STATUS = {
        "PEND":   ("·",   "dim"),
        "RUN":    ("◐",   "yellow"),
        "PASS":   ("✓",   "green"),
        "FAIL":   ("✗",   "red"),
    }

    def __init__(self, total, server, parallel, subproc_cap, max_iter):
        self.console = Console()
        self.total = total
        self.server = server
        self.parallel = parallel
        self.subproc_cap = subproc_cap
        self.max_iter = max_iter
        self.t0 = time.time()
        self.info = {}
        # Per-label state: {label: {status, attempt, errors, t_start, t_end}}
        self.state = {}
        self._live = None

    def __rich__(self):
        # Called by rich.Live on every auto-refresh tick — must return a fresh
        # renderable. Passing a pre-evaluated Table to Live() instead would
        # freeze the display at the initial snapshot.
        return self._render()

    def __enter__(self):
        self._live = Live(self, console=self.console,
                          refresh_per_second=4, screen=False)
        self._live.__enter__()
        return self

    def __exit__(self, *exc):
        if self._live:
            self._live.refresh()
            self._live.__exit__(*exc)
        return False

    def header(self, info):
        self.info = info

    def register_prompts(self, labels):
        for label in labels:
            self.state.setdefault(label, {
                "status": "PEND", "attempt": 0, "errors": [],
                "t_start": None, "t_end": None,
            })

    # State updates use atomic dict-slot replacement rather than mutating the
    # dict in place. Rich's Live refreshes _render() from a background thread
    # while asyncio tasks call these methods from the event-loop thread; an
    # in-place mutation pattern like "set status=RUN then set t_start=now"
    # can be observed mid-flight by the renderer, which then computes
    # ``time.time() - None`` and crashes the live display. The replacement
    # pattern relies on the GIL guaranteeing ``self.state[label] = new_dict``
    # is atomic — the renderer's local reference (``s = self.state[label]``)
    # always sees a fully-populated dict.

    def prompt_start(self, label):
        self.state[label] = {
            "status": "RUN",
            "attempt": 1,
            "errors": [],
            "t_start": time.time(),
            "t_end": None,
        }

    def attempt_fail(self, label, attempt, err):
        s = self.state[label]
        self.state[label] = {
            **s,
            "errors": [*s["errors"], err],
            "attempt": attempt + 1,
            # Status stays "RUN" — about to retry
        }

    def prompt_pass(self, label, attempt, elapsed):
        s = self.state[label]
        self.state[label] = {
            **s,
            "status": "PASS",
            "attempt": attempt,
            "t_end": time.time(),
        }

    def prompt_giveup(self, label, max_iter, elapsed):
        s = self.state[label]
        self.state[label] = {
            **s,
            "status": "FAIL",
            "attempt": max_iter,
            "t_end": time.time(),
        }

    def _render(self):
        wall = time.time() - self.t0
        done = sum(1 for s in self.state.values() if s["status"] in ("PASS", "FAIL"))
        passed = sum(1 for s in self.state.values() if s["status"] == "PASS")
        failed = sum(1 for s in self.state.values() if s["status"] == "FAIL")
        running = sum(1 for s in self.state.values() if s["status"] == "RUN")

        title = (
            f"jenner-measles-mcp parallel run  ·  {self.server}  ·  "
            f"fanout {self.parallel}  ·  wallclock {wall:6.1f}s  ·  "
            f"done {done}/{self.total}  "
            f"([green]{passed}✓[/green] [red]{failed}✗[/red] [yellow]{running}◐[/yellow])"
        )
        docs = self.info.get("laser_measles_docs_version", "")
        if docs:
            title += f"  ·  docs {docs}"

        table = Table(title=title, title_style="bold", expand=True,
                      pad_edge=False, show_lines=False, header_style="bold")
        table.add_column("Prompt", width=6)
        table.add_column("Status", width=6)
        table.add_column("Att.", width=6, justify="right")
        table.add_column("Elapsed", width=8, justify="right")
        table.add_column("Errors", overflow="ellipsis", no_wrap=True)

        for label in sorted(self.state):
            s = self.state[label]
            glyph, color = self.STATUS[s["status"]]
            status_txt = Text(f"{glyph} {s['status']}", style=color)
            if s["status"] == "PEND":
                att = "—"
                elapsed = "—"
            elif s["t_end"] is not None:
                att = f"{s['attempt']}/{self.max_iter}"
                elapsed = f"{s['t_end'] - s['t_start']:.1f}s"
            else:
                att = f"{s['attempt']}/{self.max_iter}"
                elapsed = f"{time.time() - s['t_start']:.1f}s"
            errs = " → ".join(_short_err(e) for e in s["errors"])
            err_text = Text(errs, style="dim red") if errs else Text("")
            table.add_row(label, status_txt, att, elapsed, err_text)

        return table


def _short_err(e: str, maxlen: int = 40) -> str:
    """Trim very long validator messages so the table column stays readable."""
    e = e.strip()
    if len(e) > maxlen:
        return e[:maxlen - 1] + "…"
    return e


def make_display(total, server, parallel, subproc_cap, max_iter, want_tui):
    if want_tui and _HAS_RICH and sys.stdout.isatty():
        return LiveDisplay(total, server, parallel, subproc_cap, max_iter)
    return LogDisplay(total, server, parallel, subproc_cap, max_iter)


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
    """Async subprocess runner with timeout. Returns (stdout, stderr, returncode).

    Spawns the child in a new session/process group so we can kill the whole
    tree on timeout. Without this, a script using multiprocessing leaves its
    Pool workers alive after we SIGKILL the parent — those orphans still hold
    the stdout/stderr write fds, so proc.communicate() never sees EOF and the
    timeout cleanup hangs.

    Cleanup paths covered:
      - Normal completion (stdout/stderr drained, rc captured)
      - Subprocess timeout (SIGKILL the process group, drain partial buffers)
      - Coroutine cancellation (Ctrl-C, sibling task raising and gather
        cancelling pending tasks) — finally block SIGKILLs the process
        group before propagating CancelledError so we don't leak a tree
        of multiprocessing workers / numba subprocesses past the runner.
    """
    proc = await asyncio.create_subprocess_exec(
        python, str(code_path.resolve()),
        cwd=str(cwd.resolve()),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    try:
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=SUBPROC_TIMEOUT_S)
            return stdout_b.decode(errors="replace"), stderr_b.decode(errors="replace"), proc.returncode
        except asyncio.TimeoutError:
            # Kill the whole process group, not just the parent.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass  # parent already exited
            # Drain whatever the parent buffered before death; with the group
            # killed the pipes will close and communicate() returns promptly.
            try:
                stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=5)
                partial_stdout = stdout_b.decode(errors="replace")
                partial_stderr = stderr_b.decode(errors="replace")
            except asyncio.TimeoutError:
                partial_stdout, partial_stderr = "", ""
            return (partial_stdout,
                    partial_stderr + f"\nTimeoutExpired: script ran >{SUBPROC_TIMEOUT_S}s",
                    -1)
    finally:
        # If we got cancelled (Ctrl-C, sibling task raised and gather is
        # tearing down peers, runner-level cleanup) the subprocess is still
        # alive — SIGKILL the whole process group so its children don't keep
        # running in the background. ProcessLookupError means it already
        # finished cleanly; that's the happy path on normal returns.
        if proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


async def validate(label: str, arg_path: Path, python: str, validation_dir: Path):
    # `arg_path` is normally the `.out` produced by executing the generated
    # script; for no-execute (prose-only) prompts it is the generated `.py`
    # itself — validators accept either (see prompt_test_suite_init/_helpers.py).
    check = validation_dir / f"{label}_check.py"
    if not check.exists():
        return True, "NO_CHECK"
    if not arg_path.exists():
        return False, "WRONG: validator input file missing"
    proc = await asyncio.create_subprocess_exec(
        python, str(check), str(arg_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_b, stderr_b = await proc.communicate()
    msg = ((stdout_b.decode(errors="replace") or stderr_b.decode(errors="replace")).strip().splitlines())
    return proc.returncode == 0, (msg[0] if msg else "(no output)")


async def one_attempt(session, prompt, out_dir, python, label, attempt,
                      validation_dir, subproc_sem, display=None,
                      no_execute=False):
    # mcp_sem is held by the caller (run_prompt_iteratively) for the whole
    # prompt lifecycle, so --parallel actually caps end-to-end prompts in
    # flight rather than just concurrent generate_code calls.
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

    # Per-attempt working directory: isolates every output the generated
    # script produces (results.json, PNG figures, ad-hoc CSV, etc.) from
    # concurrent attempts. Without this, multiple attempts running with
    # subproc-cap > 1 race on writes to shared filenames in out_dir.
    attempt_cwd = out_dir / stem
    attempt_cwd.mkdir(parents=True, exist_ok=True)

    if no_execute:
        # Prose-only prompt: the correct answer is instructions, not code.
        # Skip subprocess (no .out file). Validate directly against the .py.
        stdout, stderr, returncode = "", "", 0
        error_type = "NO_EXECUTE"
        async with subproc_sem:
            validated_pass, validation_msg = await validate(label, code_path, python, validation_dir)
        if not validated_pass:
            error_type = f"WRONG: {validation_msg}"
        return {"attempt": attempt, "code_path": code_path, "out_path": None,
                "returncode": returncode, "stderr": stderr, "stdout": stdout,
                "error_type": error_type, "validated_pass": validated_pass,
                "validation_msg": validation_msg}

    async with subproc_sem:
        stdout, stderr, returncode = await run_subprocess(python, code_path, attempt_cwd)
        # Hoist results.json out of attempt_cwd up to out_dir/<stem>.results.json
        # so the validator helper (which keys off the .out file path) finds it.
        # Any other output files stay in attempt_cwd; PNG validators derive
        # attempt_cwd from sys.argv[1] to locate them.
        results_in_cwd = attempt_cwd / "results.json"
        if results_in_cwd.exists():
            results_in_cwd.replace(out_dir / f"{stem}.results.json")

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
                                 max_iter, validation_dir, subproc_sem, mcp_sem,
                                 display=None, no_execute=False):
    # Hold mcp_sem for the entire prompt (all retry attempts + validations).
    # --parallel caps end-to-end prompts in flight, not just concurrent MCP
    # calls. With --parallel 1 only one prompt is in any state of execution
    # at a time; with the default 10 up to 10 prompts are in flight.
    async with mcp_sem:
        attempts = []
        prompt = original_prompt
        t0 = time.time()
        if display:
            display.prompt_start(label)

        for attempt in range(1, max_iter + 1):
            rec = await one_attempt(session, prompt, out_dir, python, label, attempt,
                                    validation_dir, subproc_sem, display=display,
                                    no_execute=no_execute)
            attempts.append(rec)
            if rec["validated_pass"]:
                if display:
                    display.prompt_pass(label, attempt, time.time() - t0)
                break
            if attempt < max_iter:
                code_text = rec["code_path"].read_text() if rec["code_path"] else ""
                prompt = build_retry_prompt(original_prompt, code_text,
                                            rec["stderr"], rec["stdout"], rec["returncode"],
                                            validation_msg=rec.get("validation_msg", ""))
                if display:
                    display.attempt_fail(label, attempt, rec["error_type"])
            else:
                if display:
                    display.prompt_giveup(label, max_iter, time.time() - t0)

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
            # Sibling marker `pNN_prompt.no_execute` (empty sentinel) marks a
            # prose-only prompt: skip execution and validate the generated .py
            # file text directly. Use for "how do I …" questions whose correct
            # answer is instructions rather than runnable code.
            no_execute = (prompts_dir / f"{label}_prompt.no_execute").exists()
            prompt_labels.append((label, p.read_text().strip(), no_execute))

    # Fail fast on typos in --prompts. A request like --prompts p01,p99 used to
    # silently run only p01 and exit 0 if it passed — masking the p99 typo
    # under what looked like a green run. Reject any requested label that
    # doesn't map to a known prompt file (or that's outside p01..pNN range).
    if requested:
        valid_range = {f"p{i:02d}" for i in range(1, N_PROMPTS + 1)}
        found = {row[0] for row in prompt_labels}
        unknown = requested - valid_range
        missing_files = requested - found - unknown
        if unknown or missing_files:
            problems = []
            if unknown:
                problems.append(
                    f"outside p01..p{N_PROMPTS:02d} range: {sorted(unknown)}"
                )
            if missing_files:
                problems.append(
                    f"no matching prompt file under {prompts_dir}: {sorted(missing_files)}"
                )
            print("ERROR: --prompts has problems — " + "; ".join(problems))
            sys.exit(2)

    # Fail fast if no prompts matched. A no-op run that exits 0 looks like a
    # pass in CI; a typo in --prompts or the wrong --suite-dir should be loud.
    if not prompt_labels:
        if requested:
            print(f"ERROR: --prompts {sorted(requested)!r} matched no prompt files under "
                  f"{prompts_dir}. Available: p01..p{N_PROMPTS:02d}.")
        else:
            print(f"ERROR: no prompt files found under {prompts_dir}. "
                  f"Is --suite-dir pointing at the right tree?")
        return 2

    phase = f"[{args.label}] " if args.label else ""
    print(f"\n{phase}Parallel test run — {len(prompt_labels)} prompts, "
          f"max {args.max_iter} attempts each, {args.parallel}-way fanout, "
          f"subprocess cap {args.subprocess_cap}")
    print(f"Output:  {out_dir}")
    print(f"Python:  {args.python}\n")

    mcp_sem = asyncio.Semaphore(args.parallel)
    subproc_sem = asyncio.Semaphore(args.subprocess_cap)

    t_suite = time.time()
    display = make_display(len(prompt_labels), args.server, args.parallel,
                           args.subprocess_cap, args.max_iter,
                           want_tui=not args.no_tui)

    with display:
        if isinstance(display, LiveDisplay):
            display.register_prompts([row[0] for row in prompt_labels])

        async with streamablehttp_client(args.server) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                try:
                    vi = await session.call_tool("version_info", {})
                    info = vi.structuredContent or {}
                    display.header(info)
                    # Guard against API drift: if the server's ingested docs
                    # are a different laser-core version than what's installed
                    # locally, the LLM may emit code against the wrong API and
                    # we'd blame the prompt. Same behaviour as the iterative
                    # runner. --force overrides.
                    docs_ver = info.get("laser_core_docs_version", "unknown")
                    try:
                        import importlib.metadata
                        local_ver = importlib.metadata.version("laser-core")
                    except Exception:
                        local_ver = "unknown"
                    if (docs_ver != "unknown" and local_ver != "unknown"
                            and docs_ver != local_ver):
                        msg = (f"VERSION MISMATCH: server docs={docs_ver}, "
                               f"local install={local_ver}.")
                        if _same_major(docs_ver, local_ver):
                            # Patch/minor mismatch — backward-compatible by
                            # semver; warn but proceed.
                            print(f"WARNING: {msg} Same major version — "
                                  f"proceeding (semver promises backward "
                                  f"compatibility within a major release).\n")
                        else:
                            # Different major version — API may have broken
                            # between the docs and the install.
                            major_msg = (f"{msg} Major version differs — generated "
                                         f"code is likely to use the wrong API. "
                                         f"Re-ingest the docs that match "
                                         f"{local_ver}, or pass --force to run anyway.")
                            if args.force:
                                print(f"WARNING: {major_msg}\n")
                            else:
                                print(f"ERROR: {major_msg}")
                                return 2
                except Exception as e:
                    if isinstance(display, LogDisplay):
                        print(f"Warning: version_info failed: {e}\n")

                tasks = [run_prompt_iteratively(session, label, prompt, out_dir, args.python,
                                                args.max_iter, validation_dir, subproc_sem, mcp_sem,
                                                display=display, no_execute=no_execute)
                         for label, prompt, no_execute in prompt_labels]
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


def _positive_int(value: str) -> int:
    """argparse `type=` validator: parses as int and requires the value to be >= 1.

    `--max-iter` < 1 leaves `attempts` empty so the final `attempts[-1]`
    access raises IndexError. `--parallel` and `--subprocess-cap` < 1 produce
    a degenerate Semaphore (0 = nothing can acquire, negative = ValueError on
    construction). Validate at the boundary instead.
    """
    try:
        ivalue = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
    if ivalue < 1:
        raise argparse.ArgumentTypeError(f"must be >= 1, got {ivalue}")
    return ivalue


def main():
    parser = argparse.ArgumentParser(description="Parallel prompt test runner (async fanout)")
    parser.add_argument("--server", default="http://localhost:9766/mcp")
    parser.add_argument("--python", default="/usr/bin/python3.11")
    parser.add_argument("--max-iter", type=_positive_int, default=3,
                        help="Per-prompt retry cap (>= 1, default: 3)")
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--suite-dir", default=None)
    parser.add_argument("--prompts", default=None,
                        help="Comma-separated list, e.g. p01,p02,p04")
    parser.add_argument("--label", default=None)
    parser.add_argument("--parallel", type=_positive_int, default=10,
                        help="Max prompts in flight at once (>= 1, default: 10)")
    parser.add_argument("--subprocess-cap", type=_positive_int, default=8,
                        help="Max concurrent local python3.11 processes (>= 1, default: 8)")
    parser.add_argument("--no-tui", action="store_true",
                        help="Disable the live TUI table; print plain log lines instead")
    parser.add_argument("--force", action="store_true",
                        help="Run even if the server's laser-core docs version "
                             "doesn't match the locally-installed laser-core")
    args = parser.parse_args()
    sys.exit(asyncio.run(main_async(args)))


if __name__ == "__main__":
    main()
