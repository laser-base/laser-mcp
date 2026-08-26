"""Per-request retrieval-debug report (implementation plan §8.5 / M1 acceptance criterion).

The M1 goal is not just to raise the suite score but to make *why* a prompt fails inspectable:
"for every failed prompt, the evaluation report identifies whether the failure was retrieval,
context assembly, generation, validation, or check-script mismatch."

``build_retrieval_debug`` derives a compact, JSON-serializable summary purely from the fields
already on ``LaserAgentState`` after the retrieve node runs — the query, the pinned/top-k hits,
the unique-chunk count, and a heuristic check for whether the foundational evidence classes
(node-level results access, ``BirthsByCBR(pyramid=)``, spatial migration) actually landed in
the context. If a prompt fails *and* its expected evidence is missing, the failure is a
retrieval/context-assembly gap; if the evidence is present, attention moves downstream to
generation or execution.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from laser_agent.schemas.sources import RetrievedSource

if TYPE_CHECKING:
    from laser_agent.graph.state import LaserAgentState

# Foundational evidence classes the code-gen path depends on. Each is present when every
# marker substring appears somewhere in the assembled context (case-insensitive). These mirror
# the M0 failure taxonomy (see tests/evals/README.md): results-access and BirthsByCBR were the
# 6-of-7 never-passers; migration/no-spread was the 7th.
_EVIDENCE_MARKERS: dict[str, tuple[str, ...]] = {
    "results_access": ("model.nodes",),
    "births_by_cbr_pyramid": ("birthsbycbr", "pyramid"),
    "spatial_migration": ("migration", "gravity"),
}


def _hit_summary(sources: list[RetrievedSource]) -> list[dict]:
    return [
        {
            "source_id": s.source_id,
            "section": s.section,
            "score": s.score,
            "pinned": s.pinned,
        }
        for s in sources
    ]


def evidence_present(sources: list[RetrievedSource]) -> dict[str, bool]:
    """For each evidence class, whether all its markers appear in the assembled context."""
    joined = " ".join(s.snippet for s in sources).lower()
    return {name: all(m in joined for m in markers) for name, markers in _EVIDENCE_MARKERS.items()}


def build_retrieval_debug(state: "LaserAgentState") -> dict:
    """Build a per-request retrieval-debug summary from the agent state."""
    pinned = state.pinned_context
    retrieved = state.retrieved_sources
    all_ctx = state.all_context()
    present = evidence_present(all_ctx)
    return {
        "task_type": state.task_type,
        "query": state.user_request,
        "pinned_count": len(pinned),
        "retrieved_count": len(retrieved),
        "unique_context_chunks": len({s.source_id for s in all_ctx}),
        "pinned_hits": _hit_summary(pinned),
        "retrieved_hits": _hit_summary(retrieved),
        "evidence_present": present,
        "missing_expected_evidence": sorted(k for k, v in present.items() if not v),
        "warnings": list(state.warnings),
    }
