# LASER MCP — Project Context

**Last Updated**: 2026-07-06

## Server Architecture

Three independent RAG MCP servers. Each loads its own FAISS vectorstore, exposes
`search` / `generate_code` / `version_info`, and runs on container port 8000.

| Server | Port | Module | Vectorstore | Doc source |
|--------|------|--------|-------------|------------|
| `jenner-mcp` (core) | 9765 | `main.py` | `vectorstore/` | `laser.pdf` |
| `jenner-measles-mcp` | 9766 | `main_measles.py` | `vectorstore_measles/` | `laser-measles.pdf` |
| `jenner-generic-mcp` | 9767 | `main_generic.py` | `vectorstore_generic/` | `laser-generic.md` |

**laser-generic and laser-measles are distinct projects.** laser-generic code imports
`laser.generic.*`; it has no `StateTracker` or `ResultsWriter` (those are laser-measles).

Generation model: `gpt-5-mini` (measles + generic), `gpt-4o` (core).
Review model: `gpt-4o` (all three).

## Key Commands

Run all `make` targets from a **POSIX shell** (Git Bash on Windows — plain PowerShell
uses `cmd.exe` and chokes on the `[ ! -f ]` recipes).

```bash
# Ingest docs into vectorstores (runs in Docker — no local venv required)
make ingest-core
make ingest-measles          # source: laser-measles.pdf
make ingest-generic          # source: laser-generic.md
make ingest-all

# Start / stop servers
make run-all                 # start all three as Docker daemons
make stop-all
make status                  # docker compose ps

# Register with Claude Code
make register-local          # adds jenner-mcp, jenner-measles-mcp, jenner-generic-mcp

# Rebuild a server after changing its main_*.py or vectorstore
docker compose up -d --build jenner-generic-mcp
```

## Test Suites

Three suites; shared runner infrastructure.

| Suite | Prompts | Server | Port |
|-------|---------|--------|------|
| `prompt_test_suite_core` | 20 | jenner-mcp | 9765 |
| `prompt_test_suite_measles` | 20 | jenner-measles-mcp | 9766 |
| `prompt_test_suite_generic` | **21** (p01–p21) | jenner-generic-mcp | 9767 |

### Running tests (Windows — Git Bash)

```bash
# Parallel runner (recommended, each suite runs its prompts concurrently)
PYTHONUTF8=1 make test-generic \
    PYTHON="/c/Github/Laser/laser-mcp_generic/laser-mcp/.venv/Scripts/python.exe"

make test-core   PYTHON=<abs-path>   # needs --force; server docs 0.6.0 vs installed 1.0.2
make test-measles PYTHON=<abs-path>

# Two-phase smoke gate (run_suite.sh)
cd tests
PYTHONUTF8=1 bash run_suite.sh --suite generic \
    --python "C:/Github/Laser/laser-mcp_generic/laser-mcp/.venv/Scripts/python.exe"

# Subset / label
make test-generic PROMPTS=p08,p16 LABEL=my-run PYTHON=<abs-path>
```

**Windows caveats (always required when running tests):**
- Set `PYTHONUTF8=1` — generated code contains unicode; the default cp1252 crashes `write_text`.
- Pass an **absolute** `--python` path — the runner cds into a per-attempt subdir before
  executing generated code, so a relative path fails with `WinError 2`.
- Use **Git Bash** for `make` (not PowerShell/cmd).

### Test-runner venv (measles suite)

The measles suite needs `laser-measles` installed, which the repo `.venv` omits. The Makefile
manages a dedicated venv at `/tmp/laser-measles-test-venv`:

```bash
make test-venv                          # create once (auto-created on first test run)
make test-venv-refresh                  # upgrade to latest laser-measles from PyPI
make test-measles LASER_MEASLES_VERSION=0.13.3  # pin a specific version
```

### Generic suite specifics (21 prompts)

Prompts are **category-ordered** (each validator carries `# category:` on line 1):
- p01 — sanity
- p02–p06 — functional-dynamics (SI, SIS, SEIR, SIRS, SEIRS)
- p07–p10 — functional-feature (mortality, importation, campaign, ConstantPop)
- p11–p13 — behavioral (final-size, herd immunity, R0×coverage sweep)
- p14–p15 — reproducibility (determinism, multi-run aggregation)
- p16 — extensibility (custom tracking component)
- p17–p20 — integration-spatial (2-patch, 8-patch network, CSV/PNG, multi-panel)
- p21 — functional-feature regression test for BirthsByCBR (out of strict order)

**p06 (SEIRS) is the known-soft prompt** — SEIRS endemicity at day 600 is numerically fragile
in laser.generic near I≈0; ~2/3 of first attempts need a retry (passes within the 3-attempt
budget). Accepted; see suite README for details.

## Project Structure

```
laser-mcp/
├── main.py                  # jenner-mcp (core)
├── main_measles.py          # jenner-measles-mcp
├── main_generic.py          # jenner-generic-mcp
├── ingest.py                # vectorstore ingestion (PDF, HTML, Markdown)
├── Dockerfile               # core image
├── Dockerfile.measles       # measles image
├── Dockerfile.generic       # generic image
├── Dockerfile.ingest        # ingest-only image
├── docker-compose.yml       # all three services
├── Makefile                 # all build/run/test/register targets
├── requirements.txt         # server dependencies
├── laser.pdf                # core LASER documentation
├── laser-measles.pdf        # measles documentation
├── laser-generic.md         # laser-generic docs (generated by laser-generic GHA workflow)
├── GENERIC_SUPPORT_PLAN.md  # implementation log + deferred items
├── .env                     # OPENAI_API_KEY (not committed)
├── vectorstore/             # FAISS index for core (generated)
├── vectorstore_measles/     # FAISS index for measles (generated)
├── vectorstore_generic/     # FAISS index for laser-generic (generated)
└── tests/
    ├── parallel_test_runner.py    # recommended runner (concurrent prompts)
    ├── iterative_test_runner.py   # serial runner (used by run_suite.sh)
    ├── run_suite.sh               # two-phase smoke-gate orchestrator
    ├── server_info.py             # print version_info from a running server
    ├── prompt_test_suite_core/
    ├── prompt_test_suite_measles/
    └── prompt_test_suite_generic/ # 21 prompts; see README for category map
```

## laser-generic.md — How It's Generated

`laser-generic.md` is produced by the `build-combined-doc.yml` workflow in the
`laser-generic` repo (at `C:\Github\Laser\laser-generic`). The workflow:

1. Runs `make docs-jenner` — executes all `docs/**/*.ipynb` notebooks, builds the MkDocs
   HTML site, then `docs/concat_mkdocs.py` flattens pages + API reference + executed
   notebooks into `dist/combined_mkdocs.md`.
2. Copies `dist/combined_mkdocs.md` → `laser-mcp/laser-generic.md` via an auto-PR
   (branch `auto/sync-laser-generic-doc`).

To update the vectorstore after a doc change:
```bash
# 1. In laser-generic: trigger build-combined-doc.yml (or run make docs-jenner locally)
# 2. Merge the auto-PR into laser-mcp (or copy dist/combined_mkdocs.md manually)
# 3. In laser-mcp:
make ingest-generic
docker compose up -d --build jenner-generic-mcp
```

## LASER Agent (Option A — agentic RAG backend, M0 complete)

New `laser-agent/` package (monorepo, alongside the MCP servers) implementing the Option A
agentic RAG backend. Design lives in `Design/laser_agent_implementation_plan.md`; supported
tasks in `Design/researcher_tasks.md`; M0 status in `laser-agent/docs/implementation_notes.md`.

- **Stack:** LangGraph workflow (intake → classify → retrieve → generate → validate → repair →
  finalize), Pydantic typed state, provider abstraction (`providers/`, LLM via **LiteLLM**
  behind an `LLMProvider` seam), retrieval that **reuses the existing `vectorstore_generic/`
  FAISS index**.
- **Install:** `uv pip install -e laser-agent --python .venv/Scripts/python.exe` (venv is
  uv-managed — no `pip`). `pyproject.toml` excludes litellm 1.92.0 (sdist-only; Rust build
  fails on Windows/CI), so a plain install resolves to the latest wheel-having version.
- **Run:** `laser-agent "<request>"` (real, needs `OPENAI_API_KEY`) or
  `LASER_AGENT_LLM_PROVIDER=fake laser-agent "<request>"` (offline, no key/network).
- **Test:** `cd laser-agent && PYTHONUTF8=1 ../.venv/Scripts/python.exe -m pytest -q`
  (14 offline unit tests; also runs in `.github/workflows/laser-agent-ci.yml`).
- Does **not** replace the MCP servers — they keep running; the agent is a separate backend.

## Pending Work

### laser-generic gotchas migration (in progress)
`docs/common-gotchas.md` was added to the laser-generic source repo
(`C:\Github\Laser\laser-generic`) and wired into `mkdocs.yml`. `main_generic.py`'s system
prompt was thinned to delegate to the gotchas page via retrieval. **Pending steps:**

1. Commit `common-gotchas.md` + `mkdocs.yml` change in the laser-generic repo.
2. Run `build-combined-doc.yml` to regenerate `laser-generic.md`.
3. `make ingest-generic` + `docker compose up -d --build jenner-generic-mcp`.
4. Re-run the generic suite (21/21) to confirm gotchas arrive via retrieval.

### Generic test review (paused at p09)
A close per-test review of p01–p21 is in progress. Reviewed p01–p08; resume at p09.
Changes already applied (all committed): prompt neutralization (dropped "Using laser-generic,"
preamble), p07 reframed to mortality-decline, S/E/I/R regex fix (p04–p06),
BirthsByCBR retrieval fix + p21 regression test.

## Environment Notes

- **`.venv`** — Python 3.11.15, managed by `uv`. Has `laser-generic==1.1.0`,
  `laser-core==1.0.2`, `laser-measles==0.13.3`, `mcp`, `fastmcp`, `rich`.
- **`laser-generic` source** — checked out at `C:\Github\Laser\laser-generic`
  (fork `YeChen-IDM/laser-generic`, branch `main`).
- **API key** — `OPENAI_API_KEY` in `.env` (not committed).
