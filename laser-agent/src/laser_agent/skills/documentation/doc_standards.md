# Documentation Standards (LASER Agent)

Standards for docs the agent generates alongside code/model projects, plus the scoring anchors
used to check them. Doc-quality anchors are extracted from the `documented` metric in
`project-improver/skills/project-scorer/scoring-schema.yaml`.

## Required content for a generated artifact (plan §10.3)
Every generated project should document:
- **What was generated** — purpose and scope
- **Assumptions** — parameters/choices made when the request was underspecified
- **Usage** — how to install/run
- **Source trace** — which retrieved docs/citations grounded the code (`sources.json`)
- **Validation status** — what passed/failed/was not run
- **Limitations** — known gaps, what remains for researcher review

## `documented` scoring anchors
**Tier 1** — a folder README:
- 0: no README / folder docs
- 5: partial README missing purpose or how-to-run
- 10: clear README covering purpose, installation, basic usage

**Tier 2** — one or more READMEs + at least one tutorial:
- 0: no README, no docstrings · 3: minimal README only · 5: good README, no tutorial/docstrings
- 7: README + good docstrings, no tutorial · 10: README(s) + docstrings + at least one tutorial

**Tier 3** — READMEs per folder, full docstrings, tutorials, user guide:
- 0: none · 2: README only · 4: README + some docstrings · 6: good README + full public API
  docstrings · 8: + at least one tutorial · 10: per-folder READMEs, docstrings for every
  function, tutorials, and a user guide

## Migration checklist (reference only — not scoring)
When *editing existing* LASER/EMOD docs (not generating new ones), the `emod-hub-doc-update`
skill's rules apply (centralize shared links into `bib.md`, remove deprecated resources, update
GitHub org / OS / package-index references). This is a migration aid, not part of the
doc-quality score.
