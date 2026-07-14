"""End-to-end tests against a real LLM backend (via LiteLLM) and the real FAISS index.

Run with `make test-agent-e2e`. Requires OPENAI_API_KEY (skipped otherwise) and a built
`vectorstore_generic/`. These make real API calls — they are NOT part of the offline
`make verify-agent` run.
"""

import os

import pytest

from laser_agent.graph.workflow import run_agent
from laser_agent.schemas.validation import overall_status

pytestmark = pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set — e2e requires a real LLM backend.",
)


def test_qa_end_to_end_is_grounded_and_cited(record):
    state = run_agent("How do I make recovered agents lose immunity in laser-generic?")
    record("qa_waning_immunity", state)  # persist before asserting
    assert state.task_type == "qa"
    assert state.answer and state.answer.strip()
    # Retrieval reused the real index, so we must have real citations to ground the answer.
    assert state.citations, "expected citations from the reused vectorstore"
    assert state.final_response and "Sources" in state.final_response


def test_code_generation_end_to_end_validates(record):
    state = run_agent(
        "Build a single-patch SIR model with 100000 agents, seed 100 infections, "
        "run 180 days, print peak infectious and final recovered."
    )
    record("code_sir_single_patch", state)  # persist before asserting
    assert state.task_type in ("code_snippet", "model_project")
    assert state.generated_code and "laser.generic" in state.generated_code
    assert state.validation_results, "inline validators should have run on generated code"
    # A real generation grounded in the gotchas context should at least pass the inline checks.
    assert overall_status(state.validation_results) in ("passed", "partial")
    assert state.citations
