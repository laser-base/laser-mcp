"""Typed documentation report.

Serialized into ``LaserAgentState.documentation_report`` by the documentation node(s). M1
defines the schema; M2 populates it.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Tier = Literal[1, 2, 3]


class DocumentationReport(BaseModel):
    """Result of the documentation-quality check (the `documented` metric)."""

    tier: Tier = 1
    documented_score: int = Field(ge=0, le=10)
    reason: str = ""
    missing_sections: list[str] = Field(default_factory=list)
    failed: bool = False
