"""Pinned context — critical content always injected, not left to top-k luck.

Implementation plan §7.3: top-k retrieval can miss the specific evidence a request needs
(low recall). We always pull the gotchas / quickstart / critical-API chunks via fixed anchor
queries and mark them ``pinned=True`` so generation and citations can prioritize them.

The anchor queries are seeded from the ones the existing jenner-generic-mcp server relies on
(main_generic.py ``_ANCHOR_QUERIES``); as the source doc's ``common-gotchas.md`` matures this
should shift toward retrieving that page directly.
"""

from __future__ import annotations

from laser_agent.retrieval.search import RetrievalService
from laser_agent.schemas.sources import RetrievedSource

# Kept small and high-signal on purpose: gotchas, results access, and model assembly are the
# recall failures we most need to guarantee for code generation.
_PINNED_ANCHORS = [
    "common gotchas import namespace laser.generic disease components infdurdist wandurdist "
    "expdurdist PropertySet beta nticks node-level results custom component migration gravity",
    "from laser.generic import Model model = Model(scenario, parameters) model.components "
    "model.run() minimal runnable example",
    "reading results model.nodes.S I E R arrays ticks nodes peak total final sum across nodes",
]


def get_pinned_context(service: RetrievalService, per_anchor_k: int = 2) -> list[RetrievedSource]:
    """Return a small deduplicated pinned-context package."""
    seen: set[str] = set()
    pinned: list[RetrievedSource] = []
    for anchor in _PINNED_ANCHORS:
        for src in service.search(anchor, k=per_anchor_k, pinned=True):
            if src.source_id in seen:
                continue
            seen.add(src.source_id)
            pinned.append(src)
    return pinned
