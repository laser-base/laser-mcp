"""Artifact manifest — a JSON-serializable record of what the agent produced.

Minimal for M0 (records generated files + sources + validation status). Milestone 3 expands
this into the full runnable-project layout (README/assumptions/tests/validation_report).
"""

from __future__ import annotations

from typing import Any

from laser_agent.graph.state import LaserAgentState
from laser_agent.schemas.validation import overall_status


def build_manifest(state: LaserAgentState) -> dict[str, Any]:
    """Produce a manifest dict describing the run's outputs (see plan §9.3)."""
    return {
        "task_type": state.task_type,
        "files": sorted(state.generated_files.keys()),
        "validation_status": overall_status(state.validation_results),
        "sources": [
            {"source_id": c.source_id, "section": c.section, "path": c.path, "version": c.version}
            for c in state.citations
        ],
        "assumptions": state.assumptions,
        "warnings": state.warnings,
        "retry_count": state.retry_count,
    }
