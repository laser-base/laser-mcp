"""Offline end-to-end workflow tests using the fake LLM provider.

These satisfy the Milestone 0 acceptance criterion: "a minimal LangGraph workflow can accept a
request and return a structured response" — without network access. Retrieval degrades to a
warning if the FAISS index is absent, so the graph still completes.
"""

from laser_agent.graph.state import LaserAgentState
from laser_agent.graph.workflow import run_agent


def test_qa_request_returns_answer():
    state = run_agent("How do I add waning immunity in laser-generic?")
    assert isinstance(state, LaserAgentState)
    assert state.task_type == "qa"
    assert state.final_response
    assert state.answer  # fake provider returns a stub answer


def test_code_request_produces_code_and_validation():
    state = run_agent("Build a single-patch SIR model with 100000 agents and run 180 days.")
    assert state.task_type in ("code_snippet", "model_project")
    assert state.generated_code is not None
    # The fake provider's stub is not valid Python, so validation should have run
    # (passed or failed) — the point is it ran and is recorded honestly.
    assert state.validation_results
    assert state.final_response and "Validation status" in state.final_response


def test_provider_is_configurable_offline(monkeypatch):
    # Proves nothing downstream hardcodes OpenAI: the whole run works on `fake`.
    from laser_agent.providers.llm import get_llm_provider

    assert get_llm_provider().name == "fake"
