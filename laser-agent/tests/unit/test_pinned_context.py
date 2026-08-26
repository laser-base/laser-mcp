"""Regression tests for the M1 pinned-context parity fix.

M0 used 3 thin anchors (≤6 chunks) and never passed 6 prompts whose fix chunks it failed to
retrieve (results-access, BirthsByCBR pyramid). M1 ports the MCP server's 16 anchor queries.
These tests lock that in: the code-gen pinned set must be large and must actually contain the
foundational evidence classes, while the Q&A profile stays lean.

Needs the real FAISS index (offline — no LLM/API key). The index is generated, not committed,
so these skip cleanly in environments (e.g. CI) where it is absent.
"""

import pytest

from laser_agent.retrieval.debug import evidence_present
from laser_agent.retrieval.pinned_context import anchors_for, get_pinned_context


@pytest.fixture(scope="module")
def service():
    try:
        from laser_agent.retrieval.search import get_retrieval_service

        return get_retrieval_service()
    except Exception as exc:  # noqa: BLE001 - index is generated; skip when unavailable
        pytest.skip(f"vectorstore_generic index unavailable: {exc}")


def test_code_profile_uses_full_anchor_set():
    # The code-gen profile ports the MCP server's 16 anchor queries; QA is deliberately lean.
    assert len(anchors_for("code_snippet")) == 16
    assert len(anchors_for("model_project")) == 16
    assert len(anchors_for("unknown")) == 16
    assert len(anchors_for("qa")) < len(anchors_for("code_snippet"))


def test_code_pinned_context_is_thick_and_carries_fix_evidence(service):
    pinned = get_pinned_context(service, task_type="code_snippet")
    # M0 was ≤6 chunks; the ported anchors pull far more foundational context.
    assert len(pinned) >= 20, f"expected a thick pinned set, got {len(pinned)}"

    present = evidence_present(pinned)
    # The two evidence classes behind 6 of M0's 7 never-passers must now reliably land.
    assert present["results_access"], "node-level results-access evidence missing from pinned context"
    assert present["births_by_cbr_pyramid"], "BirthsByCBR(pyramid=) evidence missing from pinned context"


def test_qa_profile_stays_lean(service):
    qa = get_pinned_context(service, task_type="qa")
    code = get_pinned_context(service, task_type="code_snippet")
    assert len(qa) < len(code)
    # Even lean, QA keeps the results-access grounding.
    assert evidence_present(qa)["results_access"]
