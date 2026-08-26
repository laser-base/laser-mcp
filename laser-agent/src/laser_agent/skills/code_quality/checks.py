"""Code-quality checks + skill entry point.

M1 STUB: the real evaluator (LLM scoring against ``rubric.md`` / ``evaluator_prompt.md`` plus
deterministic static checks) is M2. Until then the graph uses the registered ``PlaceholderSkill``
and this module exposes the intended surface only.
"""

from __future__ import annotations

from pathlib import Path

_HERE = Path(__file__).resolve().parent
RUBRIC_PATH = _HERE / "rubric.md"
EVALUATOR_PROMPT_PATH = _HERE / "evaluator_prompt.md"


def load_rubric() -> str:
    return RUBRIC_PATH.read_text(encoding="utf-8")


def load_evaluator_prompt() -> str:
    return EVALUATOR_PROMPT_PATH.read_text(encoding="utf-8")


# M2: def evaluate_code_quality(skill_input: SkillInput) -> SkillResult: ...
#     - run deterministic static checks (import namespace, node-level results access, pyramid=)
#     - call the LLM with load_evaluator_prompt() + the generated code, parse the JSON contract
#     - build a CodeQualityReport, wrap it in a SkillResult, and register() under "code_quality"
