"""LASER Agent — agentic RAG backend for LASER disease modeling (Option A).

See ``Design/laser_agent_implementation_plan.md`` for the architecture and roadmap.
This package is intentionally frontend-agnostic: the LangGraph workflow is the reusable
core, and MCP / API / CLI are thin adapters over it.
"""

__version__ = "0.0.1"
