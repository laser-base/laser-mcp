# laser-mcp

RAG-powered MCP (Model Context Protocol) servers for the [LASER](https://github.com/InstituteforDiseaseModeling/laser-core) disease modeling framework. Provides two servers that allow Claude and other MCP-compatible tools to search LASER documentation and generate model code.

## Overview

Two MCP servers are provided:

| Server | Container | Default Port | Purpose |
|--------|-----------|--------------|---------|
| `jenner-mcp` | `jenner-mcp` | 9765 | General LASER core documentation |
| `jenner-measles-mcp` | `jenner-measles-mcp` | 9766 | Measles-specific documentation |

Server toolsets differ by target:

- **`jenner-mcp`**
  - **`search(query)`** — semantic search over the indexed LASER core documentation
  - **`generate_code(prompt)`** — generates `laser-core` Python code using retrieved context + GPT

- **`jenner-measles-mcp`**
  - **`search(query)`** — semantic search over the indexed measles documentation
  - **`generate_code(prompt)`** — generates `laser-measles` Python code using retrieved context + GPT
  - **`version_info()`** — returns server version, model, and vectorstore metadata
## Prerequisites

- Python 3.11
- Docker (with daemon running)
- An OpenAI API key (for embeddings and code generation)
- A built `combined_mkdocs.md` from the [laser-measles](https://github.com/InstituteforDiseaseModeling/laser-measles) repo (for `jenner-measles-mcp`)

## Setup

### 1. Configure your API key

Create a `.env` file in the project root:

```
OPENAI_API_KEY=sk-...
```

### 2. Build the documentation artifact (laser-measles only)

The measles vectorstore is built from a combined markdown file produced by the
laser-measles repo — not from a static PDF. In the laser-measles repo, run:

```bash
make docs-jenner
# produces: dist/combined_mkdocs.md
```

This runs the full pipeline: jupytext → nbconvert → mkdocs build → concat → `dist/combined_mkdocs.md`.
See the [laser-measles README](https://github.com/InstituteforDiseaseModeling/laser-measles) for details.

### 3. Build the vectorstores

The ingest step runs entirely in Docker — no local virtual environment needed.

```bash
# Measles vectorstore (from laser-measles combined markdown):
make ingest-measles COMBINED_MD=/path/to/laser-measles/dist/combined_mkdocs.md

# Core LASER vectorstore (from laser.pdf in this repo):
make ingest-core

# Both:
make ingest-all COMBINED_MD=/path/to/laser-measles/dist/combined_mkdocs.md
```

If `laser-measles` is checked out alongside this repo, the path is typically
`../laser-measles/dist/combined_mkdocs.md`.

### 4. Start the servers

```bash
make run-all           # start both servers as Docker daemons
# or individually:
make run-core
make run-measles
```

### 5. Register the servers with Claude Code

```bash
claude mcp add jenner-mcp --transport http "http://localhost:9765/mcp"
claude mcp add jenner-measles-mcp --transport http "http://localhost:9766/mcp"
```

After registration, restart Claude Code. The following tools will be available:
- `mcp__jenner-mcp__search` / `mcp__jenner-mcp__generate_code`
- `mcp__jenner-measles-mcp__search` / `mcp__jenner-measles-mcp__generate_code`

> **Note:** If ports 9765/9766 are unavailable, override with `PORT_CORE` and `PORT_MEASLES`
> (e.g. `make run-core PORT_CORE=8080`) and update the URLs above accordingly.

## Connecting to the deployed services

The setup above runs the MCP servers locally in Docker (the **alpha** tier — where you iterate). The same servers are also deployed in AKS at **beta** (staging) and **prod** (stable) tiers, which you can point any MCP client at directly without running anything on your own machine.

| Tier | Core URL (`jenner-mcp`) | Measles URL (`jenner-measles-mcp`) | When to use |
|---|---|---|---|
| **prod** | `http://172.193.178.78/mcp` | `https://jenner-laser-ingress.westus2.cloudapp.azure.com/mcp` (TLS) | Stable. Measles has a public HTTPS ingress with a Let's Encrypt cert — use that one. |
| **beta** | `http://48.192.48.32/mcp` | `http://4.155.180.84/mcp` | Staging. New images land here first; use to validate changes before they go to prod. |
| **legacy** | `http://20.72.235.86/mcp` | `http://48.192.9.70/mcp` | Older deployments kept around for backward compat. New clients should not use these. |
| **alpha** | `http://localhost:9765/mcp` | `http://localhost:9766/mcp` | Whatever you're iterating on locally via the setup above. |

### Verify connectivity first

Before registering an endpoint, confirm it's reachable from your machine. **Use `curl`, not `ping`** — these endpoints may not respond to ICMP even when HTTP works fine, so a failed `ping` is not a reliable signal that the service is down.

**Linux / macOS / WSL / Git Bash:**

```bash
curl -sS -o /dev/null -w "%{http_code}\n" http://172.193.178.78/mcp
```

**Windows (PowerShell):**

```powershell
try {
    (Invoke-WebRequest -Uri http://172.193.178.78/mcp -UseBasicParsing).StatusCode
} catch {
    $_.Exception.Response.StatusCode.value__
}
```

(The `try`/`catch` is needed because a healthy MCP endpoint returns `406`, and `Invoke-WebRequest` throws on non-2xx by default. The earlier one-liner with `-SkipHttpErrorCheck` only works on PowerShell 7+; this form works on both Windows PowerShell 5.1 and PowerShell 7+.)

A healthy MCP endpoint returns **`406`** (Not Acceptable — `curl`/`Invoke-WebRequest` don't send the content-negotiation headers a real MCP client sends; the server is up, it just rejects this request shape). `200` would be wrong. Connection refused, timeout, or `404` means the service is down, the URL is wrong, or your machine can't reach it.

### Register with Claude Code

**Naming convention:** the bare names `jenner-mcp` and `jenner-measles-mcp` are used by `register-local` (the alpha tier — the canonical name every tool/prompt suite references). Beta and prod use explicit `-beta` and `-prod` suffixes so all three tiers can coexist without colliding in your MCP client config. If you'd rather have prod be your default `jenner-mcp`, register it by hand with the bare name (last example below) instead of running `make register-prod`.

```bash
# Prod (recommended for general use, registered with -prod suffix)
claude mcp add jenner-mcp-prod --transport http "http://172.193.178.78/mcp"
claude mcp add jenner-measles-mcp-prod --transport http "https://jenner-laser-ingress.westus2.cloudapp.azure.com/mcp"

# Beta (for testing changes before they ship to prod)
claude mcp add jenner-mcp-beta --transport http "http://48.192.48.32/mcp"
claude mcp add jenner-measles-mcp-beta --transport http "http://4.155.180.84/mcp"

# Prod under the bare name (if you don't want a local server and want prod to be the default)
claude mcp add jenner-mcp --transport http "http://172.193.178.78/mcp"
claude mcp add jenner-measles-mcp --transport http "https://jenner-laser-ingress.westus2.cloudapp.azure.com/mcp"
```

Or use the convenience make targets — they run the `claude mcp add` commands for you with the current URLs baked in:

```bash
make register-local     # register local Docker servers as jenner-mcp / jenner-measles-mcp (no suffix)
make register-beta      # register AKS beta servers as jenner-mcp-beta / jenner-measles-mcp-beta
make register-prod      # register AKS prod servers as jenner-mcp-prod / jenner-measles-mcp-prod
```

> **TLS coverage:** Only the measles **prod** ingress (`jenner-laser-ingress.westus2.cloudapp.azure.com`) has a public TLS certificate. All other endpoints are plain HTTP — fine on a trusted network, not appropriate for public use.
>
> **Claude Desktop users:** the `claude mcp add` commands above are for Claude Code CLI. Desktop also supports these MCP servers, but only via hand-edited `claude_desktop_config.json` plus an `mcp-remote` proxy. The CLI path is simpler — we recommend it for most users.
>
> **IPs / hostnames** are pinned in this README for discoverability. They're verified against `kubectl get svc -n laser-ai` on the laser-ai AKS cluster. If a row goes stale, the AKS topology is the source of truth — re-run the kubectl query and update this table.

## Common Commands

```bash
make status            # show running containers
make logs-core         # tail logs for jenner-mcp
make logs-measles      # tail logs for jenner-measles-mcp
make stop-all          # stop and remove all containers
```

Run `make help` for the full reference.

## Project Structure

```
laser-mcp/
├── main.py                # jenner-mcp server (core LASER)
├── main_measles.py        # jenner-measles-mcp server (measles)
├── ingest.py              # vectorstore ingestion script
├── Dockerfile             # core server image
├── Dockerfile.measles     # measles server image
├── Dockerfile.ingest      # ingest-only image
├── docker-compose.yml     # service definitions
├── Makefile               # all build/run/stop targets
├── requirements.txt       # Python dependencies
├── .env                   # API keys (not committed)
├── vectorstore/           # FAISS index for core LASER (generated)
├── vectorstore_measles/   # FAISS index for measles (generated)
├── laser.pdf              # LASER core documentation
└── tests/                 # prompt test suite and validators
```

## Updating the Measles Vectorstore

When laser-measles documentation changes, rebuild the artifact and re-deploy:

```bash
# In laser-measles repo:
make docs-jenner                  # produces dist/combined_mkdocs.md

# Back in laser-mcp:
make ingest-measles COMBINED_MD=../laser-measles/dist/combined_mkdocs.md
make build-measles                # bakes the new vectorstore into the image
make run-measles                  # recreates the container with the new image
```

`vectorstore_measles/` is copied into the image at build time (via a `COPY`
directive in `Dockerfile.measles`), so `build-measles` is required after every
re-ingest. `run-measles` recreates the container if the image changed.

## Running the test suite

The measles prompt suite (`tests/prompt_test_suite_measles/`, 20 prompts) hits
the MCP server and **executes** each generated Python snippet to verify it
actually runs against an installed `laser-measles`. That means the test
*runner* needs a Python with `laser-measles` installed — separate from the
laser-mcp `./venv`, which only has *server* deps (FastAPI, FAISS, OpenAI,
mcp-jupyter, …) and intentionally omits the modeling code.

The Makefile manages a dedicated test venv at `/tmp/laser-measles-test-venv/`.
First call builds it; later calls reuse it.

```bash
make test-measles                              # full suite, default LABEL
make test-measles LABEL=jenner-fix-docstrings  # tag the results folder
make test-measles PROMPTS=p11,p16              # run a subset
make test-measles SERVER=<url>                 # point at a deployed tier
```

Results land under `tests/prompt_test_suite_measles/output/parallel_<timestamp>/`
with per-prompt `.py` + `.out` files and an `iterative_summary.json`.

The same flags are available on the core suite via `make test-core`, which
runs `tests/prompt_test_suite_core/` against the `jenner-mcp` server:

```bash
make test-core                                 # full core suite
make test-core LABEL=core-baseline             # tag the results folder
make test-core PROMPTS=p01,p05                 # run a subset
make test-core SERVER=<url>                    # point at a deployed tier
```

`test-core` does **not** provision a dedicated venv — it runs in whatever
`PYTHON` resolves to (default `python3.11`), so make sure `laser-core` is
installed there before invoking it.

**After a new `laser-measles` release on PyPI**, force a fresh venv before
re-running so the runner picks up the new package:

```bash
make test-venv-refresh
make test-measles LABEL=measles-vX.Y.Z
```

To pin the runner to a specific `laser-measles` version (e.g. to reproduce a
past run against the docs build it was originally tested against):

```bash
make test-venv-refresh LASER_MEASLES_VERSION=0.13.3
```

To bypass the managed venv entirely (custom interpreter, editable install,
conda env, …) — pass `PYTHON=` on any `test-*` target:

```bash
make test-measles PYTHON=/path/to/your/python
```

## How the Measles RAG Pipeline Works

```
laser-measles/
  docs/tutorials/tut_*.py   ─→ jupytext ─→ tut_*.ipynb
                                               ↓
                                         nbconvert --execute
                                               ↓
  docs/*.md  ──────────────────────────→ dist/executed_nbs/
  src/**/*.py (docstrings)                     │
        ↓                                      │
   mkdocs build                                │
        ↓                                      │
  dist/mkdocs/ (HTML)  ──────────────→ concat_mkdocs.py
                                               ↓
                                    dist/combined_mkdocs.md   ← handoff
                                               │
laser-mcp/                                     │
  make ingest-measles  ←─────────────────────┘
        ↓
  vectorstore_measles/ (FAISS)
        ↓
  jenner-measles-mcp (Docker)
```

## MCP server design

The previous section traced how the vectorstore is built. This section is about what the running server does with it.

Each MCP server in this repo (`jenner-mcp`, `jenner-measles-mcp`) is a thin [FastMCP](https://github.com/jlowin/fastmcp) application (the core server is wired through FastAPI) that exposes three tools and answers them by retrieving from a FAISS vector store of one LASER library's documentation. The pattern is Retrieval-Augmented Generation (RAG) packaged as MCP tools — the calling AI assistant doesn't see the retrieval or the LLM call; it sees a tool that returns documentation chunks, or a tool that returns code.

### Tools

- **`search(query: str)`** — semantic search. Returns the top-5 most relevant text chunks verbatim. Pure retrieval, no model in the loop.
- **`generate_code(prompt: str)`** — same top-5 retrieval, but the chunks are then sent to an OpenAI chat model (`gpt-4o` for core, `gpt-5-mini` for measles) along with a system prompt that pins the canonical laser-core 1.0 public API. Returns Python code.
- **`version_info()`** — diagnostic. Reports server version (typically the image tag or git SHA), generation model, ingested docs version, and vectorstore chunk count. The test runners use this primarily to detect laser-core docs/API drift versus the client's local `laser-core` install.

### Two phases

**1. Ingest (offline, in Docker, one per docs version).** `ingest.py` slices the source document into ~1 KB overlapping chunks — markdown is split on heading boundaries first so sections stay coherent — runs each chunk through OpenAI's embedding API, and persists the FAISS index to disk alongside an `ingest_metadata.json` recording the docs version. The vectorstore is baked into the Docker image at build time, so each deployed image *is* a docs snapshot.

**2. Serve (every request).** The server loads the FAISS index into memory on startup. `search` calls embed the query, fetch top-k chunks, and return them. `generate_code` calls do the same retrieval, then send the chunks plus the user's prompt to OpenAI for completion under a system prompt that hard-codes correct API usage.

### What's MCP plumbing vs. what's specific to this design

The MCP protocol provides the boilerplate: tool registration, JSON-over-HTTP transport, stateless calls, client discovery. Any MCP-aware assistant (Claude Code, Claude Desktop, custom agents) can use these servers without bespoke integration. None of that is innovation — it's what any MCP server does.

What's specific to *this* design, beyond the MCP plumbing:

- **RAG packaged as a callable tool, not a chat UI.** The calling agent gets documentation lookup as a single function call. The same MCP server serves any client, and the library-author-shipped retrieval logic is reused everywhere.

- **A library author publishes an MCP server.** Each server represents one Python library. Conceptually similar to how a library publishes Sphinx docs for human readers; this is the AI-assistant equivalent. Not many libraries do this today; it's a deployment model worth borrowing.

- **Server-side opinions in `generate_code`.** The system prompt hard-codes the canonical laser-core 1.0 import patterns, `LaserFrame` construction rules, property-access conventions, and so on — and tells the model these rules override anything in retrieved context. This is what separates flaky from reliable code generation: the library maintainer enforces *current* API rather than hoping retrieval and the LLM cooperate.

- **`search` and `generate_code` as separate verbs.** A caller can ask for raw context and write code itself, or hand the prompt to the server and get code back. The prompt test suite exercises both modes independently and catches different classes of regression (retrieval quality vs. generation correctness).

- **Versioned, immutable docs snapshots.** Ingest produces an artifact (the FAISS index + metadata); the Docker image is built around it. Promotions between tiers (alpha → beta → prod) are deterministic image moves, rollbacks are atomic, and `version_info` lets every client see exactly what corpus the server is serving.

- **End-to-end test suite against the deployed MCP.** `tests/prompt_test_suite_*` calls the running server, executes the generated code as a subprocess, and validates structured outputs — so a docs regression, model regression, or prompt regression all surface before users do. "Test the knowledge base, not just the code" is uncommon and worth doing.

In short: the MCP protocol is generic; the *design choices* are deliberate — a library-author-published, version-pinned RAG service, with strict-correctness rules baked in server-side and a real end-to-end test suite.
