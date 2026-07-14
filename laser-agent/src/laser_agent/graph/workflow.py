"""Assemble the LangGraph workflow and expose a simple ``run_agent`` entry point.

    intake -> classify -> retrieve -> generate -> [validate -> (repair -> validate)* ] -> finalize

QA requests skip validation/repair. Code requests validate, and repair-loop up to the
configured retry budget before finalizing honestly with whatever status was reached.
"""

from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from laser_agent.graph import nodes
from laser_agent.graph.state import LaserAgentState


@lru_cache(maxsize=1)
def build_workflow():
    """Build and compile the agent graph (cached — construction is pure)."""
    g = StateGraph(LaserAgentState)

    g.add_node("intake", nodes.intake_node)
    g.add_node("classify", nodes.classify_node)
    g.add_node("retrieve", nodes.retrieve_node)
    g.add_node("generate", nodes.generate_node)
    g.add_node("validate", nodes.validate_node)
    g.add_node("repair", nodes.repair_node)
    g.add_node("finalize", nodes.finalize_node)

    g.add_edge(START, "intake")
    g.add_edge("intake", "classify")
    g.add_edge("classify", "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_conditional_edges("generate", nodes.route_after_generate,
                            {"validate": "validate", "finalize": "finalize"})
    g.add_conditional_edges("validate", nodes.route_after_validate,
                            {"repair": "repair", "finalize": "finalize"})
    g.add_edge("repair", "validate")
    g.add_edge("finalize", END)

    return g.compile()


def run_agent(user_request: str) -> LaserAgentState:
    """Run the workflow for a single request and return the final typed state."""
    workflow = build_workflow()
    result = workflow.invoke(LaserAgentState(user_request=user_request))
    # LangGraph returns the state as a dict-like; re-validate into the typed model.
    return LaserAgentState.model_validate(result)
