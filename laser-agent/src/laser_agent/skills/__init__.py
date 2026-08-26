"""Skill modules — reusable capabilities the workflow coordinates (plan §7).

A skill is a self-contained capability (code quality, documentation, model building,
calibration) with a uniform ``run(SkillInput) -> SkillResult`` contract, so the LangGraph
workflow can dispatch to it without bespoke wiring. Backend skills are the shared source of
truth; Claude plugins are adapters around the same rubrics (see docs/skill_integration.md).

M1 lands the interface + a registry of no-op placeholders. M2 fills in code_quality and
documentation from the extracted plugin rubrics.
"""

from laser_agent.skills.base import PlaceholderSkill, Skill
from laser_agent.skills.registry import all_skills, get_skill, register

__all__ = ["PlaceholderSkill", "Skill", "all_skills", "get_skill", "register"]
