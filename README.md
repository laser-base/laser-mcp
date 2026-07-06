# laser-mcp

RAG-powered MCP (Model Context Protocol) servers for the [LASER](https://github.com/InstituteforDiseaseModeling/laser-core) disease modeling framework. Provides two servers that allow Claude and other MCP-compatible tools to search LASER documentation and generate model code.

## Overview

Three MCP servers are provided:

| Server | Container | Default Port | Purpose |
|--------|-----------|--------------|---------|
| `jenner-mcp` | `jenner-mcp` | 9765 | General LASER core documentation |
| `jenner-measles-mcp` | `jenner-measles-mcp` | 9766 | Measles-specific documentation |
| `jenner-generic-mcp` | `jenner-generic-mcp` | 9767 | laser-generic modeling documentation |

Server toolsets differ by target:

- **`jenner-mcp`**
  - **`search(query)`** — semantic search over the indexed LASER core documentation
  - **`generate_code(prompt)`** — generates `laser-core` Python code using retrieved context + GPT

- **`jenner-measles-mcp`**
  - **`search(query)`** — semantic search over the indexed measles documentation
  - **`generate_code(prompt)`** — generates `laser-measles` Python code using retrieved context + GPT
  - **`version_info()`** — returns server version, model, and vectorstore metadata

- **`jenner-generic-mcp`**
  - **`search(query)`** — semantic search over the indexed laser-generic documentation
  - **`generate_code(prompt)`** — generates `laser-generic` Python code (imports `laser.generic`) using retrieved context + GPT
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
make run-all           # start all three servers as Docker daemons
# or individually:
make run-core
make run-measles
make run-generic
```

### 5. Register the servers with Claude Code

```bash
claude mcp add jenner-mcp --transport http "http://localhost:9765/mcp"
claude mcp add jenner-measles-mcp --transport http "http://localhost:9766/mcp"
claude mcp add jenner-generic-mcp --transport http "http://localhost:9767/mcp"
```

After registration, restart Claude Code. The following tools will be available:
- `mcp__jenner-mcp__search` / `mcp__jenner-mcp__generate_code`
- `mcp__jenner-measles-mcp__search` / `mcp__jenner-measles-mcp__generate_code`
- `mcp__jenner-generic-mcp__search` / `mcp__jenner-generic-mcp__generate_code`

> **Note:** If ports 9765/9766/9767 are unavailable, override with `PORT_CORE`,
> `PORT_MEASLES`, and `PORT_GENERIC` (e.g. `make run-core PORT_CORE=8080`) and
> update the URLs above accordingly.

## Connecting to the deployed services

The setup above runs the MCP servers locally in Docker (the **alpha** tier — where you iterate). The same servers are also deployed in AKS at **beta** (staging) and **prod** (stable) tiers, which you can point any MCP client at directly without running anything on your own machine.

| Tier | Core URL (`jenner-mcp`) | Measles URL (`jenner-measles-mcp`) | When to use |
|---|---|---|---|
| **prod** | `http://172.193.178.78/mcp` | `https://jenner-laser-ingress.westus2.cloudapp.azure.com/mcp` (TLS) | Stable. Measles has a public HTTPS ingress with a Let's Encrypt cert — use that one. |
| **beta** | `http://48.192.48.32/mcp` | `http://4.155.180.84/mcp` | Staging. New images land here first; use to validate changes before they go to prod. |
| **legacy** | `http://20.72.235.86/mcp` | `http://48.192.9.70/mcp` | Older deployments kept around for backward compat. New clients should not use these. |
| **alpha** | `http://localhost:9765/mcp` | `http://localhost:9766/mcp` | Whatever you're iterating on locally via the setup above. |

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
> **Health check:** `curl -sS -o /dev/null -w "%{http_code}\n" "<mcp-url>"` — a healthy MCP endpoint returns HTTP `406` (Not Acceptable, because curl doesn't send the MCP client's content negotiation headers). `200` would be wrong; connection-refused or `404` means the service is down or the URL is wrong.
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
├── main_generic.py        # jenner-generic-mcp server (laser-generic)
├── ingest.py              # vectorstore ingestion script
├── Dockerfile             # core server image
├── Dockerfile.measles     # measles server image
├── Dockerfile.generic     # laser-generic server image
├── Dockerfile.ingest      # ingest-only image
├── docker-compose.yml     # service definitions
├── Makefile               # all build/run/stop targets
├── requirements.txt       # Python dependencies
├── .env                   # API keys (not committed)
├── vectorstore/           # FAISS index for core LASER (generated)
├── vectorstore_measles/   # FAISS index for measles (generated)
├── vectorstore_generic/   # FAISS index for laser-generic (generated)
├── laser.pdf              # LASER core documentation
├── laser-measles.pdf      # measles documentation
├── laser-generic.md       # laser-generic documentation (combined markdown)
└── tests/                 # prompt test suites and validators
```

## Updating a Vectorstore

When a documentation source changes, replace the source file in this repo and
re-ingest. The `run-*` targets rebuild the Docker images, so the updated
vectorstore is picked up automatically.

```bash
# Core: replace laser.pdf, then
make ingest-core   && make run-core

# Measles: replace laser-measles.pdf, then
make ingest-measles && make run-measles

# laser-generic: replace laser-generic.md, then
make ingest-generic && make run-generic
```

The docs version is extracted automatically during ingest — from the PDF cover
(`Release X.Y.Z`) for core/measles, and from the markdown header
(`**laser-generic version: X.Y.Z**`) for laser-generic — and recorded in
`<vectorstore>/ingest_metadata.json`, surfaced by each server's `version_info`.

## How the laser-generic RAG Pipeline Works

The `laser-generic.md` artifact is a combined markdown of the rendered
laser-generic docs (docs pages + executed tutorials + API docstrings,
concatenated into one file with a `**laser-generic version: X.Y.Z**` header).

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

To refresh it, regenerate the combined markdown from the laser-generic docs
build and replace `laser-generic.md` here (or pass `GENERIC_MD=/path/to.md`).
