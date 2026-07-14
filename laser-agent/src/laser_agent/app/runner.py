"""Command-line runner — the first delivery surface for the LASER Agent.

    laser-agent "Build a single-patch SIR model, 100k agents, run 180 days."
    laser-agent --json "How do I add waning immunity in laser-generic?"

Frontend-agnostic by design: this just drives ``run_agent`` and prints the structured result.
An HTTP API / MCP adapter can wrap the same call later without changing the workflow.
"""

from __future__ import annotations

import argparse
import json
import sys

from laser_agent.config import get_settings
from laser_agent.graph.workflow import run_agent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the LASER Agent on a single request.")
    parser.add_argument("request", nargs="?", help="The researcher request (reads stdin if omitted).")
    parser.add_argument("--json", action="store_true", help="Emit the full structured state as JSON.")
    args = parser.parse_args(argv)

    request = args.request or sys.stdin.read()
    if not request.strip():
        parser.error("no request provided (pass an argument or pipe text on stdin)")

    settings = get_settings()
    print(
        f"[laser-agent] llm={settings.llm_provider} model={settings.generation_model} "
        f"vectorstore={settings.vectorstore_dir}",
        file=sys.stderr,
    )

    state = run_agent(request)

    if args.json:
        print(state.model_dump_json(indent=2))
    else:
        print(state.final_response or "(no response)")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
