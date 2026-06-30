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
