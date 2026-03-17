"""
Probe the generate_code MCP tool with a range of prompts to find which ones
produce immediately-runnable code. Results inform how to improve the server's
system prompt / RAG context.
"""

import asyncio
import os
import re
import subprocess
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

SERVER_URL = os.environ.get("SERVER_URL", "http://localhost:9766/mcp")
MEASLES_PYTHON = "/var/opt/idm/venv_measles_docs/bin/python3.11"
OUT_DIR = Path("prompt_outputs")

PROMPTS = [
    # --- vague / minimal ---
    (
        "minimal_vague",
        "Write a minimal laser-measles compartmental model example",
    ),
    (
        "hello_world",
        "Write the simplest possible laser-measles hello world example that runs without errors",
    ),

    # --- model-type specific ---
    (
        "compartmental_basic",
        "Write a laser-measles compartmental (SEIR) model for a single patch with 10,000 people",
    ),
    (
        "biweekly_basic",
        "Write a minimal laser-measles biweekly model example",
    ),
    (
        "abm_basic",
        "Write a minimal laser-measles ABM (agent-based model) example",
    ),

    # --- schema-explicit ---
    (
        "compartmental_schema_hint",
        (
            "Write a laser-measles compartmental model. "
            "The scenario polars DataFrame must include these columns: "
            "id (UInt32), lat (Float64), lon (Float64), pop (Int64), mcv1 (Float64). "
            "Use BaseScenario, CompartmentalParams, and Model from laser.measles.compartmental."
        ),
    ),
    (
        "compartmental_full_schema",
        (
            "Write a working laser-measles compartmental model. "
            "Build the scenario DataFrame with polars using these exact columns and types: "
            "id pl.UInt32, lat pl.Float64, lon pl.Float64, pop pl.Int64, mcv1 pl.Float64. "
            "Instantiate BaseScenario, CompartmentalParams (default), and Model, then call model.run(). "
            "Print total infected at the end."
        ),
    ),

    # --- copy-from-docs style ---
    (
        "show_example",
        "Show a complete runnable example of laser-measles compartmental model from the documentation",
    ),
    (
        "copy_hello_world",
        "Copy the hello world or getting-started example from the laser-measles documentation exactly as shown",
    ),
]


def extract_code(text: str) -> str:
    match = re.search(r"```python(.*?)```", text, re.S)
    if match:
        return match.group(1).strip()
    return text.strip()


async def probe_prompt(session: ClientSession, slug: str, prompt: str) -> dict:
    """Call generate_code, save to disk, attempt to run. Returns result dict."""
    result = await session.call_tool("generate_code", {"prompt": prompt})

    if result.structuredContent is None:
        error_text = result.content[0].text if result.content else "unknown error"
        return {"slug": slug, "status": "SERVER_ERROR", "detail": error_text}

    code_text = result.structuredContent.get("code", "")
    if not code_text:
        return {"slug": slug, "status": "EMPTY", "detail": ""}

    code = extract_code(code_text)

    OUT_DIR.mkdir(exist_ok=True)
    out_path = OUT_DIR / f"{slug}.py"
    out_path.write_text(code)

    run = subprocess.run(
        [MEASLES_PYTHON, str(out_path)],
        capture_output=True, text=True, timeout=120,
    )

    if run.returncode == 0:
        return {"slug": slug, "status": "PASS", "detail": run.stdout.strip()}
    else:
        # Grab just the last error line for the summary; full stderr is in the saved file
        stderr_lines = run.stderr.strip().splitlines()
        last_line = stderr_lines[-1] if stderr_lines else ""
        return {"slug": slug, "status": "FAIL", "detail": last_line}


async def main():
    print(f"Probing {len(PROMPTS)} prompts against {SERVER_URL}\n")
    OUT_DIR.mkdir(exist_ok=True)

    results = []

    async with streamablehttp_client(SERVER_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            for slug, prompt in PROMPTS:
                print(f"  [{slug}] ...", end="", flush=True)
                try:
                    res = await probe_prompt(session, slug, prompt)
                except Exception as e:
                    res = {"slug": slug, "status": "EXCEPTION", "detail": str(e)}
                results.append(res)
                status = res["status"]
                icon = "✅" if status == "PASS" else "❌"
                print(f" {icon} {status}")

    # --- summary ---
    print("\n" + "=" * 60)
    print(f"{'SLUG':<35} {'STATUS':<14} DETAIL")
    print("-" * 60)
    for r in results:
        detail = r["detail"][:60].replace("\n", " ") if r["detail"] else ""
        print(f"{r['slug']:<35} {r['status']:<14} {detail}")

    passed = sum(1 for r in results if r["status"] == "PASS")
    print("=" * 60)
    print(f"\n{passed}/{len(results)} prompts produced immediately-runnable code")
    if passed < len(results):
        print(f"\nGenerated scripts saved to: {OUT_DIR.resolve()}/")


if __name__ == "__main__":
    asyncio.run(main())
