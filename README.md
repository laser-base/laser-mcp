# laser-mcp

RAG-powered MCP (Model Context Protocol) servers for the [LASER](https://github.com/InstituteforDiseaseModeling/laser-core) disease modeling framework. Provides two servers that allow Claude to search LASER documentation and generate model code using retrieval-augmented generation.

## Overview

Two MCP servers are provided:

| Server | Container | Default Port | Purpose |
|--------|-----------|------|---------|
| `jenner-mcp` | `jenner-mcp` | 9765 | General LASER core documentation (`laser.pdf`) |
| `jenner-measles-mcp` | `jenner-measles-mcp` | 9766 | Measles-specific documentation (`laser-measles.pdf`) |

Each server exposes two tools:
- **`search(query)`** — semantic search over the indexed PDF documentation
- **`generate_code(prompt)`** — generates laser-core Python code using retrieved context + GPT-4o

## Prerequisites

- Python 3.11
- Docker (with daemon running)
- An OpenAI API key (for embeddings and code generation)

## Setup

### 1. Configure your API key

Create a `.env` file in the project root:

```
OPENAI_API_KEY=sk-...
```

### 2. Build the vectorstores

The ingest step runs entirely in Docker — no local virtual environment needed. You need `laser.pdf` and/or `laser-measles.pdf` in the project root.

```bash
make ingest-all        # build both vectorstores
# or individually:
make ingest-core       # laser.pdf -> vectorstore/
make ingest-measles    # laser-measles.pdf -> vectorstore_measles/
```

This builds a `laser-ingest` Docker image from `Dockerfile.ingest` (which installs all dependencies from `requirements.txt`) and runs ingestion inside that container, writing the FAISS index files to the local output directory.

### 4. Start the servers

```bash
make run-all           # start both servers as Docker daemons
# or individually:
make run-core
make run-measles
```

### 5. Register the servers with Claude

Once the servers are running, add them to Claude Code's MCP configuration:

```bash
claude mcp add jenner-mcp --transport http "http://localhost:9765/mcp"
claude mcp add jenner-measles-mcp --transport http "http://localhost:9766/mcp"
```

After registration, restart Claude Code. The following tools will be available in your session:
- `mcp__jenner-mcp__search` / `mcp__jenner-mcp__generate_code`
- `mcp__jenner-measles-mcp__search` / `mcp__jenner-measles-mcp__generate_code`

> **Note:** If ports 9765/9766 are unavailable, you can override them with `PORT_CORE` and `PORT_MEASLES` (e.g. `make run-core PORT_CORE=8080`) and update the URLs above accordingly.

## Common Commands

```bash
make status            # show running containers
make logs-core         # tail logs for jenner-mcp
make logs-measles      # tail logs for jenner-measles-mcp
make stop-all          # stop and remove all containers
make stop-core         # stop jenner-mcp only
make stop-measles      # stop jenner-measles-mcp only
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
├── Dockerfile.ingest      # ingest-only image (installs deps, runs ingest.py)
├── docker-compose.yml     # service definitions
├── Makefile               # all build/run/stop targets
├── requirements.txt       # Python dependencies
├── .env                   # API keys (not committed)
├── vectorstore/           # FAISS index for laser.pdf (generated)
├── vectorstore_measles/   # FAISS index for laser-measles.pdf (generated)
├── laser.pdf              # LASER core documentation
└── laser-measles.pdf      # Measles modeling documentation
```

## Updating the Vectorstores

If you add or replace a PDF, re-run ingestion and rebuild:

```bash
make ingest-all
make run-all
```

The `run-*` targets always rebuild the Docker images, so the updated vectorstore is picked up automatically.
