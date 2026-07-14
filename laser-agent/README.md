# LASER Agent

Agentic RAG backend for building, validating, and documenting LASER disease models.
This is the **Option A** implementation described in
[`../Design/laser_agent_implementation_plan.md`](../Design/laser_agent_implementation_plan.md).

> **Milestone 0 status.** This is the foundation skeleton: typed state, provider abstraction,
> a LangGraph workflow (intake → classify → retrieve → generate → validate → repair → finalize),
> retrieval that reuses the existing `vectorstore_generic/` FAISS index, and a harness over the
> existing 21-prompt suite. Nodes are intentionally minimal — Milestones 1–3 flesh them out.

## Why it lives here (monorepo)

The package sits inside the existing `laser-mcp` repo so it can reuse `ingest.py`,
`vectorstore_generic/`, the pinned-gotchas work, and `tests/prompt_test_suite_generic/`
without duplication. The three MCP servers keep running unchanged during the transition. The
package is self-contained under `laser-agent/` so it can be extracted to its own repo later.

## Layout

```
laser-agent/
  pyproject.toml
  src/laser_agent/
    config.py            # env-driven settings; provider selection; vectorstore path
    app/                 # delivery adapters: runner.py (CLI), api.py (placeholder)
    graph/               # state.py, nodes.py, workflow.py (LangGraph)
    providers/           # llm.py, embeddings.py — the anti-lock-in seam
    retrieval/           # index.py, search.py, pinned_context.py, ingest.py (reuse)
    validation/          # validators.py, sandbox.py, prompt_suite.py, reports.py
    artifacts/           # manifest.py (M3 expands this)
    schemas/             # sources.py, artifacts.py, validation.py (typed models)
  tests/unit/            # offline tests (fake provider, no network)
```

## Install (uses the repo's existing `.venv`)

Most runtime deps (`langgraph`, `langchain*`, `faiss-cpu`, `pydantic`, `openai`) are already in
the repo `.venv`. Install this package in editable mode (the venv is uv-managed — no `pip`):

```bash
uv pip install -e laser-agent --python .venv/Scripts/python.exe
```

> The `pyproject.toml` excludes litellm 1.92.0 (published sdist-only; its Rust build fails on
> stock Windows/CI), so a plain install resolves to the latest wheel-having version — no
> special flags needed.

## Run

```bash
# Offline structural run — no API key needed (fake LLM provider, retrieval skipped gracefully):
LASER_AGENT_LLM_PROVIDER=fake laser-agent "Build a single-patch SIR model."

# Real run (needs OPENAI_API_KEY in ../.env and a built vectorstore_generic/):
laser-agent "How do I add waning immunity in laser-generic?"
laser-agent --json "Build a single-patch SIR model, 100k agents, run 180 days."
```

## Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `LASER_AGENT_LLM_PROVIDER` | `litellm` | `litellm` (multi-backend) or `fake` (offline) |
| `LASER_AGENT_EMBEDDING_PROVIDER` | `openai` | embedding backend for FAISS query |
| `GENERATION_MODEL` | `gpt-5-mini` | LiteLLM model string; picks the backend (`gpt-5-mini`, `anthropic/claude-sonnet-5`, `bedrock/...`, `ollama/...`) |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | must match the ingested index |
| `LASER_AGENT_VECTORSTORE_DIR` | `../vectorstore_generic` | FAISS index location |
| `LASER_AGENT_RETRIEVAL_K` | `5` | top-k retrieved chunks |
| `LASER_AGENT_MAX_RETRIES` | `2` | repair-loop budget |

## Tests / verification

Two make targets (run from **Git Bash**, from the repo root — not PowerShell):

```bash
make verify-agent      # offline: unit tests (fake provider) + reuse/wiring checks — no key, no cost
make test-agent-e2e    # real end-to-end via the LLM backend — needs OPENAI_API_KEY, makes API calls
make eval-agent        # score the agent on the 21-prompt suite (generate -> execute -> pXX_check.py)
```

`make verify-agent` is:
- **Tier 1** — `laser-agent/tests/unit` on the `fake` provider (workflow, validators, provider swap), fully offline.
- **Tier 2** — `python -m laser_agent.verify`: confirms the agent reuses the existing FAISS index, the 21-prompt suite in place, and delegates ingestion to the repo-root `ingest.py`.

`make test-agent-e2e` runs `laser-agent/tests/e2e` (real QA + code-gen); those tests skip if
`OPENAI_API_KEY` is unset. Each run **persists artifacts** to
`laser-agent/tests/e2e/output/<timestamp>/` (`.md` response, `.json` full state, `.py` code) —
the path is printed in the pytest summary. Override the interpreter on either target with
`AGENT_PYTHON=<path>` (default `.venv/Scripts/python.exe`).

`make eval-agent` drives the agent over the 21-prompt suite: for each prompt it generates code,
executes it, and runs the suite's own `pXX_check.py` validator, retrying with error feedback up
to `MAX_ATTEMPTS` (default 3). Prompts run **concurrently** (`EVAL_PARALLEL`, default 8; retries
within a prompt are serial). It prints a scored summary (pass-on-first / pass-after-retry /
never-passed, plus per-category rates) and writes generated code, `.out` files, and
`summary.json` to `laser-agent/tests/evals/output/<timestamp>/`. It makes many live API calls
and runs generated code, so `AGENT_PYTHON` must have `laser-generic` installed.

```bash
make eval-agent                                # all 21 prompts, 3 attempts each, 8-way parallel
make eval-agent PROMPTS=p01,p04,p11            # a subset
make eval-agent MAX_ATTEMPTS=1 EVAL_PARALLEL=12 # tune retry budget / concurrency
```

Lower `EVAL_PARALLEL` if concurrent laser-generic sims thrash your CPU or you hit API rate limits.

Scored results across milestones are tracked in
[`tests/evals/README.md`](tests/evals/README.md) (current M0 baseline: **14/21**).

To run pytest directly instead of via make:

```bash
LASER_AGENT_LLM_PROVIDER=fake PYTHONUTF8=1 \
  .venv/Scripts/python.exe -m pytest laser-agent/tests/unit -q
```
