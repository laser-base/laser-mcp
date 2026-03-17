"""
run_prompt.py — send a prompt through search -> generate_code and run the result.

Usage:
    python run_prompt.py <prompt.txt> [--server URL] [--python PATH] [--out-dir DIR]

Defaults:
    --server  http://localhost:9766/mcp
    --python  /usr/bin/python3.11
    --out-dir ./prompt_outputs

Flow:
    1. Read prompt text from <prompt.txt>
    2. Call search(query=prompt) -> retrieve doc context
    3. Call generate_code(prompt=<context + original prompt>) -> get code
    4. Strip markdown fences, write to a timestamped .py file
    5. Run it with the specified Python, capture output
    6. Write stdout+stderr to a matching .out file
    7. Print a summary
"""

import argparse
import asyncio
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client


def extract_code(text: str) -> str:
    match = re.search(r"```python(.*?)```", text, re.S)
    if match:
        return match.group(1).strip()
    return text.strip()


async def run(prompt: str, server_url: str, python: str, out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)

    async with streamablehttp_client(server_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # --- Step 1: search ---
            print(f"[1/3] Searching docs for context...")
            search_result = await session.call_tool("search", {"query": prompt})
            chunks = search_result.structuredContent.get("results", []) if search_result.structuredContent else []
            context = "\n\n".join(chunks)
            print(f"      Retrieved {len(chunks)} chunk(s) ({len(context)} chars)")

            # --- Step 2: generate_code with context injected into prompt ---
            augmented_prompt = f"""Documentation context retrieved for this request:

{context}

---

User request:
{prompt}"""

            print(f"[2/3] Calling generate_code with augmented prompt...")
            gen_result = await session.call_tool("generate_code", {"prompt": augmented_prompt})

            if gen_result.structuredContent is None:
                error = gen_result.content[0].text if gen_result.content else "unknown error"
                print(f"      ERROR from server: {error}", file=sys.stderr)
                return 1

            code_raw = gen_result.structuredContent.get("code", "")
            if not code_raw:
                print("      ERROR: generate_code returned empty code", file=sys.stderr)
                return 1

            code = extract_code(code_raw)

            # --- Step 3: write generated code ---
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            stem = f"generated_{ts}"
            py_path = out_dir / f"{stem}.py"
            out_path = out_dir / f"{stem}.out"

            py_path.write_text(code)
            print(f"      Code written to: {py_path}")

            # --- Step 4: run it ---
            print(f"[3/3] Running with {python}...")
            run_result = subprocess.run(
                [python, str(py_path)],
                capture_output=True, text=True, timeout=120,
            )

            combined_output = ""
            if run_result.stdout:
                combined_output += "=== stdout ===\n" + run_result.stdout
            if run_result.stderr:
                combined_output += "=== stderr ===\n" + run_result.stderr
            combined_output += f"\n=== exit code: {run_result.returncode} ===\n"

            out_path.write_text(combined_output)
            print(f"      Output written to: {out_path}")

            # --- Summary ---
            print()
            if run_result.returncode == 0:
                print("✅ PASS")
                if run_result.stdout:
                    print(run_result.stdout.strip())
            else:
                print("❌ FAIL")
                last_err = run_result.stderr.strip().splitlines()
                for line in last_err[-5:]:
                    print(f"  {line}")

            return run_result.returncode


def main():
    parser = argparse.ArgumentParser(
        description="Run a prompt through search -> generate_code -> execute",
        epilog=(
            "Prompt sources (pick one):\n"
            "  positional file:  run_prompt.py prompt.txt\n"
            "  --prompt string:  run_prompt.py --prompt 'Give me a basic model'\n"
            "  stdin:            echo 'Give me...' | run_prompt.py -"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "prompt_file", nargs="?",
        help="Path to a .txt file containing the prompt, or '-' to read from stdin",
    )
    parser.add_argument("--prompt", "-p", help="Prompt text passed directly on the command line")
    parser.add_argument("--server", default="http://localhost:9766/mcp", help="MCP server URL")
    parser.add_argument("--python", default="/usr/bin/python3.11", help="Python interpreter to run generated code")
    parser.add_argument("--out-dir", default="prompt_outputs", help="Directory for generated files and outputs")
    args = parser.parse_args()

    if args.prompt:
        prompt = args.prompt.strip()
    elif args.prompt_file == "-":
        prompt = sys.stdin.read().strip()
    elif args.prompt_file:
        prompt_path = Path(args.prompt_file)
        if not prompt_path.exists():
            print(f"Error: prompt file not found: {prompt_path}", file=sys.stderr)
            sys.exit(1)
        prompt = prompt_path.read_text().strip()
    else:
        parser.print_help()
        sys.exit(1)

    if not prompt:
        print("Error: prompt is empty", file=sys.stderr)
        sys.exit(1)

    print(f"Prompt: {prompt[:120]}{'...' if len(prompt) > 120 else ''}")
    print(f"Server: {args.server}")
    print()

    rc = asyncio.run(run(prompt, args.server, args.python, Path(args.out_dir)))
    sys.exit(rc)


if __name__ == "__main__":
    main()
