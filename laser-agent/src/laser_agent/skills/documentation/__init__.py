"""Documentation skill module (backend standards for generating/checking generated docs).

M1: assets + schema only (see README.md). M2 implements ``checks.py`` and registers real
``documentation`` / ``documentation_quality`` skills.
"""

from laser_agent.skills.documentation.schema import DocumentationReport

__all__ = ["DocumentationReport"]
