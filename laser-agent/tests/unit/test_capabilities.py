"""M1 workflow-expansion tests: skill registry, placeholder nodes, and no-regression routing.

Offline (fake provider). Node-level tests need no FAISS index; the full run_agent tests rely on
retrieval degrading gracefully when the index is absent (as in CI).
"""

from laser_agent.graph import nodes
from laser_agent.graph.state import LaserAgentState
from laser_agent.graph.workflow import run_agent
from laser_agent.schemas.skills import SkillInput, SkillResult
from laser_agent.skills.registry import all_skills, get_skill, register
from laser_agent.skills.base import PlaceholderSkill


# --- registry / skills -------------------------------------------------------

def test_registry_seeds_placeholders_returning_not_run():
    skills = all_skills()
    for name in ("code_quality", "documentation", "documentation_quality", "model_builder", "calibration"):
        skill = skills[name]
        result = skill.run(SkillInput(user_request="x", task_type="code_snippet"))
        assert isinstance(result, SkillResult)
        assert result.status == "not_run"
        assert result.skill_name == name


def test_register_replaces_by_name():
    class DummySkill:
        name = "code_quality"

        def run(self, skill_input):  # noqa: ANN001, ARG002
            return SkillResult(skill_name=self.name, status="passed", summary="ok")

    original = get_skill("code_quality")
    try:
        register(DummySkill())
        assert get_skill("code_quality").run(SkillInput(user_request="x", task_type="qa")).status == "passed"
    finally:
        register(original)  # restore placeholder so other tests see the default


# --- placeholder nodes -------------------------------------------------------

def test_capability_node_is_noop_when_not_routed():
    state = LaserAgentState(user_request="x", task_type="code_snippet")  # empty capability_route
    assert nodes.code_quality_evaluator_node(state) == {}
    assert nodes.calibration_router_node(state) == {}


def test_capability_node_runs_placeholder_when_routed():
    state = LaserAgentState(user_request="x", task_type="code_snippet", capability_route=["code_quality"])
    update = nodes.code_quality_evaluator_node(state)
    assert len(update["skill_results"]) == 1
    assert update["skill_results"][0].status == "not_run"
    assert update["code_quality_report"]["status"] == "not_run"
    assert any("code_quality" in t for t in update["decision_trace"])


# --- routing preserves the M0 thin path --------------------------------------

def test_router_sends_empty_route_to_finalize():
    assert nodes.route_after_router(LaserAgentState(user_request="x")) == "finalize"
    assert nodes.route_after_router(LaserAgentState(user_request="x", capability_route=["code_quality"])) == "capabilities"


def test_default_code_run_matches_m0_shape():
    # Default route is empty → capability chain skipped; outputs identical in shape to M0.
    state = run_agent("Build a single-patch SIR model with 100000 agents and run 180 days.")
    assert state.task_type in ("code_snippet", "model_project")
    assert state.generated_code is not None
    assert state.validation_results
    assert state.final_response and "Validation status" in state.final_response
    assert state.capability_route == []
    assert state.skill_results == []  # no capability ran
    assert any(t.startswith("capability_router") for t in state.decision_trace)


def test_default_qa_run_still_answers():
    state = run_agent("How do I add waning immunity in laser-generic?")
    assert state.task_type == "qa"
    assert state.answer and state.final_response
    assert state.skill_results == []
