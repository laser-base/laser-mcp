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

When laser-measles documentation changes, rebuild the artifact and re-ingest:

```bash
# In laser-measles repo:
make docs-jenner

# Back in laser-mcp:
make ingest-measles COMBINED_MD=../laser-measles/dist/combined_mkdocs.md
make run-measles
```

The `run-*` targets rebuild the Docker images, so the updated vectorstore is
picked up automatically.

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
