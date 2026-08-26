# Code Quality Skill (backend module)

Backend-ready extraction of the **`project-improver`** Claude plugin's quality rubric, so the
LASER Agent can evaluate generated code with the same standards researchers apply by hand — with
no runtime dependency on the plugin (plan §5.3, §7.3).

## Status
**M1: assets only (design-time).** The graph node `code_quality_evaluator_node` currently runs a
`PlaceholderSkill` that returns `not_run`. **M2** implements `checks.py` and registers a real
skill under the name `code_quality`, driven by `rubric.md` + `evaluator_prompt.md`.

## Source of truth
Extracted from the `project-improver` plugin (installed at
`~/.claude/plugins/cache/starsim-marketplace/project-improver/0.1.0/`):
- `skills/project-scorer/scoring-schema.yaml` → `rubric.md` (correct / clear / concise anchors + weights)
- `agents/quality-scorer.md` → `evaluator_prompt.md` (exploration checklist + JSON output contract)

The plugin remains the upstream source; when its rubric changes, re-sync these files (see
`laser-agent/docs/skill_integration.md`). This module — not the plugin — is what the backend runs.

## Files
| File | Role |
|---|---|
| `rubric.md` | Scoring anchors (0/mid/10) for correct, clear, concise, per tier + category weights |
| `evaluator_prompt.md` | LLM prompt: what to inspect, how to score, JSON output contract |
| `schema.py` | `CodeQualityReport` — typed result mirrored into `state.code_quality_report` |
| `checks.py` | Deterministic static checks (M2) + the skill entry point (`run`) |
