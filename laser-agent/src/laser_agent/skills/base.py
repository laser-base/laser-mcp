"""Skill interface (plan §7.2, §14) and a no-op placeholder implementation."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from laser_agent.schemas.skills import SkillInput, SkillResult


@runtime_checkable
class Skill(Protocol):
    """Common shape for every capability. Implementations must be side-effect-light and return
    a structured, inspectable ``SkillResult`` (never raise to hide a failure — plan §12.1)."""

    name: str

    def run(self, skill_input: SkillInput) -> SkillResult: ...


class PlaceholderSkill:
    """A skill that honestly reports ``not_run`` until a later milestone implements it.

    Lets the graph carry the full set of capability extension points now (M1) without pretending
    to do work it can't yet do.
    """

    def __init__(self, name: str, milestone: str) -> None:
        self.name = name
        self.milestone = milestone

    def run(self, skill_input: SkillInput) -> SkillResult:  # noqa: ARG002 - placeholder ignores input
        return SkillResult(
            skill_name=self.name,
            status="not_run",
            summary=f"'{self.name}' is a placeholder capability; implementation scheduled for {self.milestone}.",
            metadata={"placeholder": True, "milestone": self.milestone},
        )
