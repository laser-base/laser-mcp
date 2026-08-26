"""Pinned context — critical content always injected, not left to top-k luck.

Implementation plan §8.3: top-k retrieval can miss the specific evidence a request needs
(low recall). We always pull the gotchas / model-assembly / results-access / spatial chunks via
a fixed set of *anchor queries* and mark them ``pinned=True`` so generation and citations can
prioritize them.

The anchor queries are ported verbatim from the existing jenner-generic-mcp server
(``main_generic.py`` ``_ANCHOR_QUERIES``), which scores 21/21 on the generic suite. The M0
agent used only 3 thin anchors and scored 14/21; the head-to-head eval attributed the gap to
this thin pinned context (see ``tests/evals/README.md``). Porting the full 16-anchor set is the
M1 retrieval-parity fix.

Retrieval is **per-task-profiled** (plan §8.5 "per-task retrieval profiles"): code-generation
and model-project tasks get the full foundational set; Q&A gets a lean set (it already retrieves
on the question itself and skips code validation), keeping QA cheap.
"""

from __future__ import annotations

from laser_agent.graph.state import TaskType
from laser_agent.retrieval.search import RetrievalService
from laser_agent.schemas.sources import RetrievedSource

# Ported verbatim from main_generic.py `_ANCHOR_QUERIES` (the MCP path that scores 21/21).
# These reliably pull the foundational, correction-bearing chunks — Model assembly, disease
# components, vital dynamics (incl. the `BirthsByCBR(..., pyramid=)` signature), seeding,
# node-level results access, and gravity/migration setup — that top-k on the user query misses.
_CODE_ANCHORS = [
    "from laser.generic import Model model = Model(scenario, parameters) model.components model.run() hello world example",
    "from laser.generic.SIR import Susceptible Infectious Recovered Transmission SIR model components add_component",
    "from laser.generic.SI import Susceptible Infectious Transmission SI SIS model state",
    "from laser.generic.vitaldynamics import BirthsByCBR MortalityByCDR ConstantPopVitalDynamics births deaths crude birth rate; from laser.core.demographics import AliasedDistribution load_pyramid_csv; pyramid = AliasedDistribution(stable_age_dist); BirthsByCBR(model, birthrate_map, pyramid=pyramid)",
    "from laser.generic.importation import Infect_Random_Agents seed_infections_randomly seed initial infections importation",
    "from laser.generic.utils import PropertySet ValuesMap get_default_parameters parameters scenario patches population",
    "common gotchas import namespace disease components infdurdist wandurdist expdurdist PropertySet beta nticks inf_mean LaserFrame node-level results custom component step migration distance gravity",
    "MigrationComponent2D get_gravity_migration_matrix gravity pops distances row normalize model.nodes.count step move agents between patches",
    "laser.generic spatial multi-patch gravity distance get_centroids migration network model.params PropertySet seed_infections_in_patch",
    "reading results model.nodes.S model.nodes.I model.nodes.E model.nodes.R arrays ticks nodes peak total final time series",
    "collecting results plotting laser.generic model output report node arrays save csv png",
    "from laser.generic.immunization import ImmunizationCampaign RoutineImmunization vaccination coverage age period",
    "from laser.generic.SIS import Susceptible Infectious Transmission SIS endemic; SIRS SEIRS waning immunity wandurdist Recovered return to susceptible",
    "from laser.core.distributions import exponential poisson constant_int gamma build infdurdist expdurdist wandurdist duration distribution callable",
    "attack rate final outbreak size SIR R0 fraction ever infected recovered; parameter sweep grid",
    "laser.generic scenario DataFrame patch id population lat lon parameters set_seed reproducible",
]

# Q&A doesn't generate code, so it doesn't need the full assembly set — but a couple of
# high-signal anchors keep answers grounded in correct import paths and gotchas.
_QA_ANCHORS = [
    "common gotchas import namespace laser.generic disease components infdurdist wandurdist expdurdist node-level results",
    "reading results model.nodes.S model.nodes.I model.nodes.E model.nodes.R arrays ticks nodes peak total final",
]

# Per-task retrieval profiles (plan §8.5). code_snippet / model_project / unknown → full set;
# qa → lean set.
_PROFILES: dict[TaskType, list[str]] = {
    "qa": _QA_ANCHORS,
    "code_snippet": _CODE_ANCHORS,
    "model_project": _CODE_ANCHORS,
    "unknown": _CODE_ANCHORS,
}


def anchors_for(task_type: TaskType) -> list[str]:
    """The anchor-query set for a task type (defaults to the full code-gen set)."""
    return _PROFILES.get(task_type, _CODE_ANCHORS)


def get_pinned_context(
    service: RetrievalService,
    task_type: TaskType = "code_snippet",
    per_anchor_k: int = 3,
) -> list[RetrievedSource]:
    """Return a deduplicated pinned-context package for the given task profile.

    ``per_anchor_k=3`` matches the MCP server's anchor pass (``main_generic.py``: k=3 per
    anchor). Dedup is by ``source_id`` (content hash), so the same chunk pulled by multiple
    anchors is kept once.
    """
    seen: set[str] = set()
    pinned: list[RetrievedSource] = []
    for anchor in anchors_for(task_type):
        for src in service.search(anchor, k=per_anchor_k, pinned=True):
            if src.source_id in seen:
                continue
            seen.add(src.source_id)
            pinned.append(src)
    return pinned
