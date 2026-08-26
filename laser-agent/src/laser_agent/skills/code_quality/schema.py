"""Typed code-quality report (mirrors project-improver's per-metric JSON contract).

Serialized into ``LaserAgentState.code_quality_report`` by the code-quality node. M1 defines the
schema; M2 populates it.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Tier = Literal[1, 2, 3]


class MetricScore(BaseModel):
    score: int = Field(ge=0, le=10)
    weight: int
    reason: str = ""


class CodeQualityReport(BaseModel):
    """Weighted quality score for a generated artifact (correct/clear/concise)."""

    tier: Tier = 1
    correct: MetricScore
    clear: MetricScore
    concise: MetricScore
    failed: bool = False  # True if a serious correctness violation → weighted_score forced to 0

    @property
    def weighted_score(self) -> float:
        """0–10 weighted quality score: (correct*7 + clear*2 + concise*1) / 10."""
        if self.failed:
            return 0.0
        num = self.correct.score * 7 + self.clear.score * 2 + self.concise.score * 1
        return num / 10
