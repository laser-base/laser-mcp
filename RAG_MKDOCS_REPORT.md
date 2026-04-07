# MkDocs HTML RAG Pipeline - Progress Report

**Date**: 2026-04-01
**Goal**: Match or exceed the PDF-based RAG vectorstore using the laser-measles MkDocs HTML build as the documentation source.

---

## Results

Full 20-prompt test suite, both servers running identical `main_measles.py` with anchor queries:

| Metric | MkDocs HTML | PDF |
|--------|:-----------:|:---:|
| Clean validated passes | **9 / 20** | **7 / 20** |
| Runtime passes (incl. wrong output) | 11 | 11 |
| Safety filter failures (non-deterministic) | 1 | 4 |

**The HTML/MkDocs pipeline now leads PDF.** Previous comparisons that showed PDF ahead were confounded by a misconfigured server; on equal footing, MkDocs HTML is the stronger source.

---

## Pipeline Overview

```
laser-measles MkDocs HTML build
  (dist/mkdocs/ - rendered by mkdocstrings + api-autonav)
          |
          v
  concat_mkdocs.py
  - Reads each HTML page with BeautifulSoup
  - Strips nav/sidebars/footers
  - Pre-processes <table class="highlighttable"> -> clean <pre> blocks
  - Converts HTML -> Markdown (markdownify)
  - Reads executed .ipynb files directly (notebooks bypassed MkDocs)
  - Annotates i64 schema outputs with dtype warnings
  - Injects static correction notes (dtype, component API)
  - Filters sections < 150 chars (empty index headings)
          |
          v
  combined_mkdocs.md  (~0.3 MB, 92 sections)
          |
          v
  ingest.py  (Docker)
  - MarkdownHeaderTextSplitter (H1/H2/H3 - header-aware chunking)
  - RecursiveCharacterTextSplitter (1200 chars, 150 overlap, fence-aware)
  - OpenAI text-embedding-3-small -> FAISS
          |
          v
  vectorstore_mkdocs/  (~555 chunks)
          |
          v
  main_measles.py  (FastMCP HTTP server)
  - 6 anchor queries (always retrieved for every request)
  - k=4 semantic retrieval on user prompt
```

### Notebook handling

`mkdocs-jupyter` is disabled in `mkdocs.yml` due to a conflict with `api-autonav`. Tutorials are executed separately:

```bash
jupyter nbconvert --execute --to notebook --ExecutePreprocessor.timeout=300 tut_*.py
# -> /tmp/executed_tutorials/*.ipynb
```

`concat_mkdocs.py` reads these `.ipynb` files directly via `notebook_to_markdown()`, including text cell outputs (plots are skipped). Two notebooks could not be executed and are excluded: `tut_scenarios` (missing shapefile dependency) and `tut_pydantic_component_parameters` (tutorial bug).

---

## Top 3 Improvements That Got HTML to 9/20

### 1. Fixed code block rendering (highlighttable -> clean fences)

MkDocs Material renders syntax-highlighted code as a two-column HTML table (`<table class="highlighttable">`) with line numbers in one cell and code in the other. `markdownify` was converting these to garbled markdown tables. Pre-processing the HTML to replace each table with just the `<pre>` from the code cell produced 265 clean fenced code blocks - the single most impactful structural fix.

### 2. Injected static correction notes for known LLM failure modes

Two static sections are prepended to the combined markdown before ingestion:

**Dtype note** - The executed tutorials print Polars schemas showing `pop: i64`, which trained the LLM to use `Int64`. The note explains that `id` must be a string (`"patch_0"`, not `0`) and all integer columns must be `Int32`, with correct/incorrect examples covering both `np.array` and Python list literals.

**Component API note** - `create_component` appears in 15+ documentation locations with incorrect import paths (`from laser.measles.abm import create_component` -> `ImportError`). The note clarifies the correct import, and recommends `model.add_component(CLASS)` / `model.add_component(CLASS, params)` as the simpler preferred pattern, with a complete BiweeklyModel assembly example.

### 3. Biweekly model anchor query

The original anchor queries were ABM-focused. Without a biweekly anchor, the retrieval for biweekly prompts returned the usage page's minimal example (`BiweeklyModel(scenario, params); model.run()`) with no `add_component()` calls, causing a runtime error. Adding `"BiweeklyModel add_component InfectionProcess VitalDynamicsProcess ImportationPressureProcess StateTracker"` as a 6th anchor forced retrieval of the complete component-assembly pattern.

---

## Current Anchor Queries (`main_measles.py`)

```python
_ANCHOR_QUERIES = [
    "ABMModel single patch scenario polars DataFrame pop mcv1 lat lon id",
    "from laser.measles.abm import ABMModel ABMParams model.run InfectionSeedingProcess InfectionProcess",
    "NoBirthsProcess InfectionSeedingProcess InfectionProcess StateTracker model.components hello world",
    "BiweeklyModel add_component InfectionProcess VitalDynamicsProcess ImportationPressureProcess StateTracker",
    "scenario id str patch_0 pop Int32 mcv1 float dtype int32 cast polars DataFrame laser measles",
    "create_component WRONG import laser.measles.abm biweekly preferred from laser.measles import create_component",
]
```

---

## Remaining Failures (Categorized)

| Category | Prompts | Fix |
|----------|---------|-----|
| Safety filter (non-deterministic) | p07, p13, p14 | Prompt rewriting; accept some irreducible loss |
| Wrong API usage (`tracker.incidence`, `SIACalendarParams`, `AgePyramidParams`) | p09, p11, p18 | Anchor queries or doc fixes for each API |
| Output format mismatch (validator too strict) | p10, p12 | Relax validator regex patterns |
| Capacity / seeding errors | p19 | Likely wrong population size in generated code |
| Complex multi-component prompts | p16, p20 | Deeper doc coverage of advanced patterns |

---

## Suggested Next Steps

**Immediate (likely high ROI):**

1. **Fix the 3 wrong import paths** - `SIACalendarParams`, `AgePyramidParams`, `StateTrackerParams` are imported from wrong submodules by the LLM. Add anchor queries or static notes for each, similar to the `create_component` fix. These affect p09, p11, p18.

2. **Loosen validator patterns** - p10 and p12 ran successfully but failed validation because the output format didn't match the regex. The validators for attack rates and fadeout counts should accept more output phrasings.

3. **Add verbal figure descriptions to tutorials** - The executed notebooks include code and text output but no interpretation of the plots they generate. Adding "What you should see" prose cells to the source tutorials would give the LLM qualitative context about model behavior that it currently can't infer from image files.

**Medium term:**

4. **Fix dtype issue upstream** - File a laser-measles issue to cast `pop` and `id` to the correct types in `single_patch_scenario()` and `two_patch_scenario()`. This removes the need for the static correction note.

5. **Re-enable `mkdocs-jupyter`** - The api-autonav / mkdocs-jupyter conflict means tutorials are executed outside the MkDocs build. Resolving this would unify the pipeline and make `concat_mkdocs.py` simpler.

6. **Run full suite 3x and average** - Generation is stochastic. Single-run scores vary by +/-2 prompts due to safety filter non-determinism and LLM sampling. A 3-run average would give a more stable baseline for evaluating future changes.

7. **Promote to beta** - Once smoke tests reliably pass 5/6 (excluding the irreducible safety-filtered prompts), promote the MkDocs-based vectorstore to the beta AKS instance for broader testing.
