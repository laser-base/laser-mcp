"""Assemble the LangGraph workflow and expose a simple ``run_agent`` entry point.

    intake -> classify -> retrieve -> generate -> [validate -> (repair -> validate)* ]
           -> capability_router -> [capability chain]* -> finalize

QA requests skip validation/repair. Code requests validate, and repair-loop up to the
configured retry budget. The capability_router then decides whether any extension capabilities
(code quality, documentation, model building, calibration) run; with the M1 default empty route
it goes straight to finalize, preserving the M0 thin path exactly.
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
    # Capability extension points (M1 placeholders; no-op unless on capability_route).
    g.add_node("capability_router", nodes.capability_router_node)
    g.add_node("code_quality_evaluator", nodes.code_quality_evaluator_node)
    g.add_node("documentation_generator", nodes.documentation_generator_node)
    g.add_node("documentation_quality", nodes.documentation_quality_node)
    g.add_node("model_builder", nodes.model_builder_node)
    g.add_node("calibration_router", nodes.calibration_router_node)
    g.add_node("finalize", nodes.finalize_node)

    g.add_edge(START, "intake")
    g.add_edge("intake", "classify")
    g.add_edge("classify", "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_conditional_edges("generate", nodes.route_after_generate,
                            {"validate": "validate", "capabilities": "capability_router"})
    g.add_conditional_edges("validate", nodes.route_after_validate,
                            {"repair": "repair", "capabilities": "capability_router"})
    g.add_edge("repair", "validate")
    # Empty route → finalize (M0 thin path); else run the capability chain, converging on finalize.
    g.add_conditional_edges("capability_router", nodes.route_after_router,
                            {"finalize": "finalize", "capabilities": "code_quality_evaluator"})
    g.add_edge("code_quality_evaluator", "documentation_generator")
    g.add_edge("documentation_generator", "documentation_quality")
    g.add_edge("documentation_quality", "model_builder")
    g.add_edge("model_builder", "calibration_router")
    g.add_edge("calibration_router", "finalize")
    g.add_edge("finalize", END)

    return g.compile()


def run_agent(user_request: str) -> LaserAgentState:
    """Run the workflow for a single request and return the final typed state."""
    workflow = build_workflow()
    result = workflow.invoke(LaserAgentState(user_request=user_request))
    # LangGraph returns the state as a dict-like; re-validate into the typed model.
    return LaserAgentState.model_validate(result)
