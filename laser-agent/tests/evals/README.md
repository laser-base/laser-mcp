# Agent Suite Evaluation

This directory holds the **agent-vs-suite evaluation**: `make eval-agent` drives the LASER
Agent over the 21-prompt generic suite (`tests/prompt_test_suite_generic/`), executing each
generated script and scoring it with the suite's own `pXX_check.py` validators, with
error-feedback retries. See the runner at `src/laser_agent/eval.py` and usage in the top-level
`laser-agent/README.md`.

Per-run artifacts (generated code, `.out` files, `summary.json`) land in
`output/<timestamp>/` (gitignored). This file is the **running record of results across
milestones** — add a row to the log each time the score is re-baselined.

## Results log

| Date | System | Model | Attempts | Pass rate | 1st-try / after-retry / never | Notes |
|------|--------|-------|----------|-----------|-------------------------------|-------|
| 2026-07-14 | **MCP+RAG server** (reference) | gpt-5-mini | 3 | **21/21 (100%)** | 9 / 12 / 0 | Original `jenner-generic-mcp`, run on the same corpus/model. The bar to reach. |
| 2026-07-13 | **Agent M0** | gpt-5-mini | 3 | **14/21 (67%)** | 3 / 11 / 7 | First agent baseline. Failures are context/retrieval gaps (see below). |

---

## Agent M0 vs MCP+RAG server (head-to-head, 2026-07-14)

Both runs used **the same model (`gpt-5-mini`), the same corpus (`vectorstore_generic`, docs
v1.1.0, 2762 chunks), the same 21 prompts + validators, and the same 3-attempt budget**. The
only difference is the generation path, so this isolates it.

| Metric | MCP+RAG server | Agent (M0) |
|--------|:--------------:|:----------:|
| Pass rate (≤3 attempts) | **21/21 (100%)** | **14/21 (67%)** |
| Pass on 1st attempt | 9/21 (43%) | 3/21 (14%) |
| Pass after retry | 12/21 | 11/21 |
| Never passed | 0 | 7 (p02,p05,p12,p14,p16,p19,p21) |

**Key finding: the MCP server hit the *same* error classes as the agent — but recovered from
all of them within 3 attempts, and the agent did not.** On attempt 1 the MCP server also threw
results-access `AttributeError`s (p04, p09, p18, p19, p20, p21), wrong-output failures
(p12, p13, p14, p16), a SIS burnout (p03) and a `BirthsByCBR` `TypeError` (p10) — yet every one
passed by attempt 2–3.

Why the MCP server recovers and the agent doesn't:

- The MCP `generate_code` tool re-runs **16 fixed anchor queries on every call** (including
  retries) that reliably pull the foundational chunks — *reading node-level results*, the
  `BirthsByCBR(..., pyramid=pyramid)` signature, and gravity/migration setup. The agent's M0
  pinned context is only **3 thin anchors** and doesn't carry those corrections dependably.
- Direct evidence: the agent **never** passes **p21** (`BirthsByCBR` missing `pyramid`); the MCP
  server's anchor query #4 literally contains the correct `pyramid=` signature, so it fixes p21
  on attempt 2. Same story for the results-access gotcha (agent's 5 hardest failures).

**Takeaway → M1:** port the MCP server's rich anchor-query retrieval (especially results-access,
`BirthsByCBR`, and spatial/migration) into the agent's pinned context. This is the single
highest-leverage change and should close most of the 33-point gap. First-attempt quality
(14% → 43%) is the secondary win from the same change.

---

## M0 baseline — detail (2026-07-13)

Command: `make eval-agent` (gpt-5-mini, 3 attempts, 8-way parallel, ~5.8 min).
By category: sanity 1/1 · functional-dynamics 3/5 · functional-feature 4/5 · behavioral 2/3 ·
reproducibility 1/2 · integration-spatial 3/4 · extensibility 0/1.

| Prompt | Category | Result | Att. | Detail |
|--------|----------|--------|------|--------|
| p01 | sanity | PASS | 2/3 | peak infectious = 7979, final recovered = 64829 |
| p02 | functional-dynamics | **FAIL** | –/3 | `AttributeError: 'dict' object has no attribute 'nticks'` |
| p03 | functional-dynamics | PASS | 3/3 | peak infectious = 53339, final infectious = 52594 (endemic) |
| p04 | functional-dynamics | PASS | 2/3 | final S=40821 E=2 I=3 R=159174 |
| p05 | functional-dynamics | **FAIL** | –/3 | `AttributeError: 'DataFrame' object has no attribute 'nodeid'` |
| p06 | functional-dynamics | PASS | 3/3 | final S=28535 E=2813 I=5321 R=163331 (endemic SEIRS) |
| p07 | functional-feature | PASS | 3/3 | population declined 100000 → 95011 |
| p08 | functional-feature | PASS | 1/3 | total imported = 39, peak infectious = 1199 |
| p09 | functional-feature | PASS | 3/3 | vaccinated in campaign = 33886, peak infectious = 21113 |
| p10 | functional-feature | PASS | 2/3 | population conserved 200000 → 200000; births=deaths=14304 |
| p11 | behavioral | PASS | 1/3 | attack rate = 0.902 |
| p12 | behavioral | **FAIL** | –/3 | `AttributeError: 'DataFrame' object has no attribute 'nodeid'` |
| p13 | behavioral | PASS | 3/3 | 9 sweep results; R0=3.5 attack 0.970 (cov 0.0) → 0.000 (cov 0.9) |
| p14 | reproducibility | **FAIL** | –/3 | `AttributeError: 'DataFrame' object has no attribute 'nodeid'` |
| p15 | reproducibility | PASS | 2/3 | runs = 5, mean peak = 6360.6, std peak = 63.1 |
| p16 | extensibility | **FAIL** | –/3 | `AttributeError: 'DataFrame' object has no attribute 'nodeid'` |
| p17 | integration-spatial | PASS | 1/3 | patch 0 peak = 21066, patch 1 peak = 14795 (spread via migration) |
| p18 | integration-spatial | PASS | 2/3 | patches infected = 8 / 8 |
| p19 | integration-spatial | **FAIL** | –/3 | `INVALID: total infected = 0.0, expected > 0` |
| p20 | integration-spatial | PASS | 2/3 | CSV + multi-panel PNG saved; total infected = 66886 |
| p21 | functional-feature | **FAIL** | –/3 | `TypeError: BirthsByCBR.__init__() missing 1 required positional argument: 'pyramid'` |

### Failure taxonomy (7 never-passed)

All failures are **context/retrieval gaps, not harness bugs** — the agent's inline validators
(syntax + top-level import) pass, so the errors only surface at execution, which the eval
harness (not the agent) currently retries on.

1. **Results/params accessed as DataFrame/dict — 5 of 7 (p02, p05, p12, p14, p16).**
   `'DataFrame' has no attribute 'nodeid'` / `'dict' has no attribute 'nticks'`. The agent
   reads model results the wrong way; results are **node-level arrays**. Highest-leverage fix.
2. **`BirthsByCBR` missing `pyramid` — p21.** The documented gotcha isn't reaching the prompt.
3. **Spatial no-spread — p19.** Generated 5-patch model produced `total infected = 0`
   (seeding/migration not wired so infection never spread).

### Fix targets (→ M1/M2)

- **M1 — retrieval/context:** thicken pinned context and improve retrieval scoring so the
  results-access and `BirthsByCBR` gotchas reliably land in the generation prompt (deliver the
  `common-gotchas` page via retrieval). Addresses causes 1 and 2 (6 of 7 failures).
- **M2 — execution in the agent's own loop:** wire `validation/sandbox.py` `dry_run` into
  `validate_node` so the agent self-repairs on execution errors (today only the eval harness
  retries on those).

## Reproduce

```bash
make eval-agent                       # full 21, 3 attempts, 8-way parallel
make eval-agent PROMPTS=p02,p05,p21   # re-check specific failures while iterating
```
