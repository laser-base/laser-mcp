"""Documentation checks + skill entry points.

M1 STUB: real generation/quality-check logic (driven by ``doc_prompt.md`` /
``doc_standards.md``) is M2. Until then the graph uses registered ``PlaceholderSkill``s and this
module exposes the intended surface only.
"""

from __future__ import annotations

from pathlib import Path

_HERE = Path(__file__).resolve().parent
DOC_STANDARDS_PATH = _HERE / "doc_standards.md"
DOC_PROMPT_PATH = _HERE / "doc_prompt.md"

# Required content sections a generated artifact's docs must cover (see doc_standards.md).
REQUIRED_SECTIONS = ("what", "assumptions", "usage", "sources", "validation", "limitations")


def load_doc_standards() -> str:
    return DOC_STANDARDS_PATH.read_text(encoding="utf-8")


def load_doc_prompt() -> str:
    return DOC_PROMPT_PATH.read_text(encoding="utf-8")


# M2: def generate_documentation(skill_input) -> SkillResult: ...   (registers "documentation")
#     def check_documentation(skill_input) -> SkillResult: ...      (registers "documentation_quality")
