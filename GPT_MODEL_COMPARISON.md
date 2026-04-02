# GPT Model Comparison for RAG-Based Code Generation

**Date**: 2026-04-01
**Project**: LASER MCP Server — jenner-measles-mcp
**Task**: Select the best OpenAI generation model for a RAG-powered measles modeling assistant

---

## Background

The MCP server uses a RAG pipeline to generate Python code for the `laser-measles` library. A
user submits a natural-language modeling request; the server retrieves relevant documentation
chunks from a FAISS vectorstore and passes them along with the request to an OpenAI chat model,
which produces a runnable Python script.

We evaluated several OpenAI models as the generation backend against a fixed 20-prompt test suite.
All runs used the same vectorstore (MkDocs HTML build, ~555 chunks, `text-embedding-3-small`
embeddings) and the same retrieval logic (6 anchor queries + k=4 semantic pass).

---

## Test Suite

- **20 prompts** covering ABM, BiweeklyModel, and CompartmentalModel usage
- Prompts range from simple single-patch outbreaks (p01) to multi-community SIA campaigns (p17) and age-pyramid tracking (p18)
- Each generated script is executed with `python3.11`; stdout is validated against a per-prompt
  checker that looks for specific numeric outputs or file artifacts
- Three outcome categories:
  - **PASS** — ran successfully and output matched the validator
  - **WRONG** — ran successfully but output format did not match the validator regex
  - **FAIL** — runtime error, import error, or safety filter refusal

---

## Results Summary

| Model | Validated PASS | Runtime pass (incl. WRONG) | Safety filter hits | Notes |
|-------|:--------------:|:--------------------------:|:------------------:|-------|
| gpt-4o | 0--2 / 20 | 2--4 | 0 | Hallucinated API names throughout (`SurveillanceProcess`, `GravityTravelProcess`, etc.) |
| gpt-5 | 9 / 20 | 11 | 1--4 | Strong accuracy but safety filter non-deterministically blocks epidemiology prompts |
| **gpt-5-mini** | **9 / 20** | **11** | **0** | Same accuracy as gpt-5, zero safety filter hits — current baseline |
| gpt-4.1 | 7 / 20 | 10 | 2 | Safety filter returns; `create_component` hallucination worse than gpt-5-mini |
| gpt-5.4-mini | 4 / 20 | 6 | 6 | Worst result: more safety hits than gpt-5 itself, high hallucination rate |

---

## Key Findings

### 1. gpt-5-mini is the sweet spot

`gpt-5-mini` matches `gpt-5` on validated accuracy (9/20) while eliminating safety filter
refusals entirely. The safety filter is non-deterministic — a single prompt can pass one run and
be blocked the next — so removing it as a variable is a meaningful improvement to test stability.

### 2. Bigger is not better for this task

`gpt-5.4-mini` (the mini variant of the latest generation) performed worst overall: 6 safety
filter hits on a 20-prompt epidemiology suite, more than the full `gpt-5`. Newer and larger
models appear to have more aggressive content filtering for biology/epidemiology topics.

### 3. gpt-4o is unsuitable

`gpt-4o` was tested early on as the original default. It consistently hallucinated
`laser-measles` API names that do not exist (`SurveillanceProcess`, `FadeOutTracker`,
`GravityTravelProcess`), producing near-zero validated passes. It is not a viable generation
model for this RAG pipeline.

### 4. gpt-4.1 is a reasonable fallback

`gpt-4.1` achieved 7/20 validated passes with only 2 safety hits. It handles some prompts that
gpt-5-mini struggles with, but it hallucinates `create_component` import paths more frequently
(4 failures vs ~2 for gpt-5-mini). Not better overall, but a reasonable alternative if
gpt-5-mini becomes unavailable.

### 5. The `create_component` hallucination is model-independent

All models tested (except gpt-4o, which had bigger problems) hallucinated
`from laser.measles.abm import create_component` despite a static correction note and a
dedicated anchor query in the vectorstore. This is a documentation gap, not a model selection
issue. The correct import is `from laser.measles import create_component`, or preferably
`model.add_component(CLASS)`.

---

## Safety Filter Behaviour

OpenAI's safety filter blocks certain epidemiology prompts with:

```
Invalid prompt: we've limited access to this content for safety reasons.
This type of information may be used to benefit or to harm people.
```

This affects prompts that mention disease transmission parameters, importation rates, or
vaccination coverage in a modeling context. The filter is:

- **Non-deterministic**: the same prompt may pass or fail on different runs
- **Model-dependent**: gpt-5-mini triggers it 0 times; gpt-5.4-mini triggers it 6 times on the
  same 20 prompts
- **Not content-dependent in an obvious way**: the blocked prompts (p04, p06, p08, p14, p17)
  are not obviously more sensitive than the ones that pass

There is no known workaround other than choosing a model with a lighter safety posture.

---

## Recommendation

**Use `gpt-5-mini` as the generation model.** It is the current default for both the production
and beta MCP instances.

To override for testing:

```bash
docker run ... -e GENERATION_MODEL=gpt-5-mini ...
```

---

## Test Environment

- **Vectorstore**: MkDocs HTML build of `laser-measles` docs (~555 chunks)
- **Embeddings**: `text-embedding-3-small`
- **Retrieval**: 6 fixed anchor queries + k=4 semantic search per request
- **Execution**: `python3.11` with `laser-measles` installed in `/var/opt/idm/venv_measles_docs/`
- **Test runner**: `tests/run_test_suite.sh` + per-prompt validators in `tests/prompt_test_suite/validation/`
- **Date of comparison**: 2026-04-01
