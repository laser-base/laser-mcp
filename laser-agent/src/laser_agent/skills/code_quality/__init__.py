"""Code-quality skill module (backend extraction of the project-improver plugin rubric).

M1: assets + schema only (see README.md). M2 implements ``checks.py`` and registers a real
``code_quality`` skill.
"""

from laser_agent.skills.code_quality.schema import CodeQualityReport, MetricScore

__all__ = ["CodeQualityReport", "MetricScore"]
