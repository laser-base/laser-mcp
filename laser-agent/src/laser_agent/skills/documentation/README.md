# Documentation Skill (backend module)

Backend-ready standards for generating and checking documentation of generated LASER
code/projects (README, assumptions, usage, source trace, limitations — plan §7.4, §10.3).

## Status
**M1: assets only (design-time).** The graph nodes `documentation_generator_node` and
`documentation_quality_node` currently run `PlaceholderSkill`s returning `not_run`. **M2**
implements `checks.py` and registers real skills under `documentation` / `documentation_quality`.

## Source of truth — and a caveat
Unlike code quality, there is **no single upstream doc-quality plugin**:

- **Primary source — `documented` metric rubric.** Seeded from the `documented` metric Tier
  1/2/3 anchors in `project-improver/skills/project-scorer/scoring-schema.yaml` (see
  `doc_standards.md`). This is the doc-*quality* rubric.
- **Secondary reference — `emod-hub-doc-update` skill** (`C:\Github\EMOD_HUB\emod_skills\
  skills\emod-hub-doc-update\SKILL.md`). This is an EMOD-Hub doc-**migration** checklist (link
  centralization, deprecated-resource removal, org/OS/index updates), **not** a generic
  doc-quality rubric. It is referenced only as a migration checklist, not as the scoring basis.

**Open decision (flagged for review):** if IDM later publishes a dedicated documentation-quality
plugin, re-point this module's primary source to it. See `laser-agent/docs/skill_integration.md`.

## Files
| File | Role |
|---|---|
| `doc_standards.md` | What generated docs must contain + `documented` scoring anchors |
| `doc_prompt.md` | LLM prompts: generate docs, then check them |
| `schema.py` | `DocumentationReport` — typed result mirrored into `state.documentation_report` |
| `checks.py` | Presence/quality checks (M2) + skill entry points |
