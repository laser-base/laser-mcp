"""Skill registry — maps a capability name to the Skill that implements it.

Capability names are the contract shared by ``LaserAgentState.capability_route``, the graph's
placeholder nodes, and this registry. M1 seeds one placeholder per planned capability; M2+
replaces a placeholder by re-registering a real implementation under the same name.
"""

from __future__ import annotations

from laser_agent.skills.base import PlaceholderSkill, Skill

# Capability name -> milestone it's scheduled for. Keep in sync with the graph's placeholder
# nodes (graph/nodes.py) and the plan's roadmap (§11).
_PLACEHOLDERS: dict[str, str] = {
    "code_quality": "M2",
    "documentation": "M2",
    "documentation_quality": "M2",
    "model_builder": "M3",
    "calibration": "M5",
}

_REGISTRY: dict[str, Skill] = {}


def register(skill: Skill) -> None:
    """Register (or replace) a skill under its ``name``."""
    _REGISTRY[skill.name] = skill


def get_skill(name: str) -> Skill | None:
    return _REGISTRY.get(name)


def all_skills() -> dict[str, Skill]:
    return dict(_REGISTRY)


for _name, _milestone in _PLACEHOLDERS.items():
    register(PlaceholderSkill(_name, _milestone))
