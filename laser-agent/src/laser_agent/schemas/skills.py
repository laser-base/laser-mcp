"""Skill input/result schemas (implementation plan §7.2).

A *skill* is a reusable capability the workflow can invoke — code-quality evaluation,
documentation generation/checking, model building, calibration. Each has the same contract so
new capabilities plug into the graph without bespoke wiring, and their outputs stay inspectable
(structured status + issues + recommendations, never hidden reasoning — plan §10.3).

M1 lands the schema and no-op placeholder skills; M2+ fills in real implementations.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from laser_agent.schemas.artifacts import GeneratedArtifact
from laser_agent.schemas.sources import RetrievedSource
from laser_agent.schemas.validation import ValidationResult

SkillStatus = Literal["passed", "partial", "failed", "not_run"]


class SkillInput(BaseModel):
    """Everything a skill needs to run, assembled from the current agent state."""

    user_request: str
    task_type: str
    files: dict[str, str] = Field(default_factory=dict)
    sources: list[RetrievedSource] = Field(default_factory=list)
    validation_results: list[ValidationResult] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SkillResult(BaseModel):
    """Structured, inspectable output of a skill run."""

    skill_name: str
    status: SkillStatus = "not_run"
    summary: str = ""
    issues: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    artifacts: list[GeneratedArtifact] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
