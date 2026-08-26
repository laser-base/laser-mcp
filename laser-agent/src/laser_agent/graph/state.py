"""Agent state schema — the single object threaded through the LangGraph workflow.

Follows implementation plan §6.3. Each node reads explicit fields and writes only the fields
it owns (plan §12.3). Warnings accumulate rather than raising, so failures stay inspectable.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from laser_agent.schemas.artifacts import GeneratedArtifact
from laser_agent.schemas.skills import SkillResult
from laser_agent.schemas.sources import RetrievedSource
from laser_agent.schemas.validation import ValidationResult

TaskType = Literal["qa", "code_snippet", "model_project", "unknown"]


class LaserAgentState(BaseModel):
    # --- input ---
    user_request: str

    # --- planning / classification ---
    task_type: TaskType = "unknown"
    plan: list[str] = Field(default_factory=list)

    # --- retrieval ---
    retrieved_sources: list[RetrievedSource] = Field(default_factory=list)
    pinned_context: list[RetrievedSource] = Field(default_factory=list)

    # --- generation ---
    generated_code: Optional[str] = None
    generated_files: dict[str, str] = Field(default_factory=dict)
    answer: Optional[str] = None
    artifacts: list[GeneratedArtifact] = Field(default_factory=list)

    # --- validation / repair ---
    validation_results: list[ValidationResult] = Field(default_factory=list)
    retry_count: int = 0

    # --- capability routing / skills (plan §6.3) ---
    # Which capability branches this request should run (beyond the core RAG path). Placeholder
    # capabilities (code quality, documentation, model building, calibration) are M1 scaffolding;
    # the default route reproduces the M0 thin path.
    capability_route: list[str] = Field(default_factory=list)
    skill_results: list[SkillResult] = Field(default_factory=list)
    code_quality_report: Optional[dict] = None
    documentation_report: Optional[dict] = None
    calibration_report: Optional[dict] = None
    # Inspectable, high-level "what/why" trace — NOT hidden chain-of-thought (plan §10.3).
    decision_trace: list[str] = Field(default_factory=list)
    artifact_manifest: Optional[dict] = None

    # --- assembly / output ---
    citations: list[RetrievedSource] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    final_response: Optional[str] = None

    def all_context(self) -> list[RetrievedSource]:
        """Pinned context first, then top-k retrieved — the order handed to generation."""
        return [*self.pinned_context, *self.retrieved_sources]
