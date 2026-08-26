# Skill Integration — Shared Source of Truth

How the LASER Agent's backend skills relate to the Claude plugins they were extracted from
(plan §5.3, §7.5). Written in M1; skills implemented in M2+.

## Principle

The **backend skill module is the source of truth** for what the agent runs. Claude plugins are
*adapter/delivery* experiences layered on the same rubrics — never a runtime dependency of the
backend (plan §2.2, §13.6).

```
Shared rubric / prompt / checklist  (versioned in laser-agent/src/laser_agent/skills/<skill>/)
        |
        |-- backend LangGraph node   (what the agent actually executes)
        |-- Claude plugin            (adapter for Claude Code users)
        |-- future MCP tool / API    (other delivery surfaces)
```

This avoids two failure modes: (a) backend logic drifting from the plugin researchers trust, and
(b) the backend being locked to the Claude runtime.

## Inventory (as of M1)

| Capability | Backend module | Upstream Claude source | Kind |
|---|---|---|---|
| Code quality | `skills/code_quality/` | `project-improver` plugin — `skills/project-scorer/scoring-schema.yaml` (rubric) + `agents/quality-scorer.md` (prompt) | quality rubric ✓ |
| Documentation | `skills/documentation/` | `documented` metric anchors in the same `scoring-schema.yaml`; `emod-hub-doc-update` skill referenced only as a *migration* checklist | quality rubric (primary) + migration aid (secondary) |

Upstream locations (outside this repo):
- `~/.claude/plugins/cache/starsim-marketplace/project-improver/0.1.0/`
- `C:\Github\EMOD_HUB\emod_skills\skills\emod-hub-doc-update\SKILL.md`

## Sync rules

1. **Backend is authoritative at runtime.** The graph imports only from
   `laser_agent.skills.*`; it must never import or shell out to a plugin.
2. **Extract, don't reference.** Copy the rubric/prompt/checklist text into the backend module so
   the agent is self-contained and reproducible. Record provenance in each module's `README.md`.
3. **Re-sync on upstream change.** When a plugin rubric changes, update the extracted files and
   note the sync in the module README. Keep the plugin and backend semantically aligned.
4. **One name per capability.** The capability name (`code_quality`, `documentation`, …) is the
   contract shared by `LaserAgentState.capability_route`, the graph nodes, and the skill registry
   (`skills/registry.py`). Replacing a placeholder = registering a real skill under the same name.

## Open decisions (flagged for review)

- **Documentation rubric source is weak.** There is no dedicated doc-quality plugin; we seed from
  the generic `documented` metric anchors. If IDM later ships a documentation-quality plugin,
  re-point `skills/documentation/` to it.
- **Code-quality scope.** M2 will decide whether to score only the `quality` category
  (correct/clear/concise) per generated artifact, or also surface `documented`/`reproducible`
  for full generated *projects* (M4).
