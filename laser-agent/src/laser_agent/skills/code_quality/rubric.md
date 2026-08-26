# Code Quality Rubric (LASER Agent)

Extracted from `project-improver/skills/project-scorer/scoring-schema.yaml`. Generated LASER
code/snippets are evaluated at **Tier 1** (one-off/exploratory) by default; generated *runnable
model projects* (M4) move to **Tier 2**. Score each metric 0–10.

## Category / metric weights
The code-quality skill covers the **quality** category (the usability/safety categories are
out of scope for a single generated artifact):

| Metric | within-weight | Notes |
|---|---|---|
| correct | 7 | `fail_on_serious`: a serious correctness violation → status `failed`, score 0 |
| clear | 2 | |
| concise | 1 | |

Weighted quality score = `(correct*7 + clear*2 + concise*1) / 10`.

## Tier 1 anchors (default for generated snippets)
**correct** — appears to work as intended; no tests expected
- 0: obviously broken or scientifically incorrect results
- 5: appears to work but suspicious logic / unverified outputs
- 7: appears to work and is consistent with its stated purpose
- 10: validated through representative usage

**clear** — will still make sense in 1–3 months
- 0: confusing names/structure
- 5: readable but needs effort to re-orient
- 10: understandable with minimal effort

**concise** — no egregious duplication
- 0: large copy-pasted blocks
- 5: some obvious duplication
- 10: no egregious duplication

## Tier 2 anchors (generated runnable projects, M4)
**correct**: 0 broken · 3 known bugs · 5 works but no tests · 7 basic tests · 10 good coverage inc. edge cases
**clear**: 0 no structure · 3 one large file · 5 some modularization, sparse docs · 7 good modular + comments · 10 well-modular, descriptive, good docstrings
**concise**: 0 extensive duplication · 5 some duplication / missed library use · 10 no excessive duplication, libraries used appropriately

## LASER-specific correctness signals (agent addendum)
Beyond the generic rubric, treat these as serious correctness violations for `laser.generic`
(sourced from the suite failure taxonomy / `common-gotchas`):
- results read as a DataFrame/dict instead of **node-level arrays** (`model.nodes.S/I/E/R`)
- `BirthsByCBR(...)` constructed without the required `pyramid=` argument
- importing from `laser_generic` (underscore) or `laser.measles`
- a spatial model that produces `total infected = 0` (seeding/migration not wired)
