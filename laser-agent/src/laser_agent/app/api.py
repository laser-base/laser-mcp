"""HTTP API adapter (placeholder for Milestone 1).

Kept as a thin function now so the delivery boundary exists without pulling in a web framework
during M0. Milestone 1 will expose ``handle_request`` behind an internal API endpoint (plan
§10, M1 "Internal API endpoint or runner"). The MCP server can call this same function.
"""

from __future__ import annotations

from typing import Any

from laser_agent.graph.workflow import run_agent


def handle_request(user_request: str) -> dict[str, Any]:
    """Run the agent and return a JSON-serializable response payload."""
    state = run_agent(user_request)
    return {
        "task_type": state.task_type,
        "final_response": state.final_response,
        "answer": state.answer,
        "generated_code": state.generated_code,
        "validation_results": [r.model_dump() for r in state.validation_results],
        "citations": [c.model_dump() for c in state.citations],
        "assumptions": state.assumptions,
        "warnings": state.warnings,
    }
