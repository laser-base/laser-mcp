.PHONY: help venv install setup ingest-core ingest-measles ingest-generic ingest-init ingest-all \
        build-core build-measles build-generic build-init build-all \
        push-core push-measles push-generic push-init \
        run-core run-measles run-generic run-init run-all \
        stop-core stop-measles stop-generic stop-init stop-all \
        status logs-core logs-measles logs-generic logs-init \
        test-suite test-suite-ci test-measles test-core test-generic test-init check-init-static \
        register-local register-beta register-prod \
        clean clean-all _build-ingest-image

# Measles docs source: the laser-measles documentation PDF in this repo.
# Override on the command line: make ingest-measles MEASLES_PDF=/path/to/laser-measles.pdf
MEASLES_PDF ?= laser-measles.pdf

# laser-generic docs source: the combined markdown produced by the laser-generic
# docs build (header "**laser-generic version: X.Y.Z**"). Override with GENERIC_MD=...
GENERIC_MD ?= laser-generic.md

# laser-init docs source: the combined markdown produced by laser-init's
# `make docs-jenner` target.
#
# DEPENDENCY (2026-07-14): the `docs-jenner` target lives on the laser-init
# `feat/geodata-services` branch and has NOT been merged to laser-init main
# yet. Until it does, `make ingest-init` needs a local checkout of that
# branch (or an explicit INIT_MD=/path/to/combined_mkdocs.md override).
INIT_MD ?= ../laser-init/dist/combined_mkdocs.md

# Python and virtual environment settings
PYTHON := python3.11
VENV := venv
VENV_BIN := $(VENV)/bin
PIP := $(VENV_BIN)/pip
PYTHON_VENV := $(VENV_BIN)/python

# ── Test-runner environment ──────────────────────────────────────────────────
# The parallel test runner *executes* the generated Python code in a separate
# interpreter — so that interpreter must have laser-measles (and its transitive
# laser-core) installed, which the laser-mcp ./venv intentionally does not.
# We build a dedicated venv under /tmp so it stays outside the repo and gets
# reaped by the OS. test-measles / test-suite / test-suite-ci all depend on
# the sentinel below so the venv is created once and reused on later runs.
TEST_VENV ?= /tmp/laser-measles-test-venv
TEST_VENV_PYTHON := $(TEST_VENV)/bin/python
# Empty (default) = install the latest laser-measles from PyPI. Pin via
# LASER_MEASLES_VERSION=0.13.3 if you need to match a specific docs build.
LASER_MEASLES_VERSION ?=

# Port configuration (can be overridden: make run-core PORT_CORE=8000)
PORT_CORE ?= 9765
PORT_MEASLES ?= 9766
PORT_GENERIC ?= 9767
PORT_INIT ?= 9768

# Default target - show help
help:
	@echo "LASER MCP Server Management"
	@echo "============================"
	@echo ""
	@echo "Setup & Installation:"
	@echo "  make venv          - Create local virtual environment with $(PYTHON) (optional, for local dev only)"
	@echo "  make install       - Install dependencies into venv (optional, for local dev only)"
	@echo "  make setup         - Complete local setup: venv + install (optional, for local dev only)"
	@echo ""
	@echo "Build Vectorstores (runs in Docker - no local venv required):"
	@echo "  make ingest-core    - Build core LASER vectorstore (laser.pdf -> vectorstore/)"
	@echo "  make ingest-measles - Build measles vectorstore (laser-measles.pdf -> vectorstore_measles/)"
	@echo "                        Override source with MEASLES_PDF=/path/to/laser-measles.pdf"
	@echo "  make ingest-generic - Build laser-generic vectorstore (laser-generic.md -> vectorstore_generic/)"
	@echo "                        Override source with GENERIC_MD=/path/to/laser-generic.md"
	@echo "  make ingest-init    - Build laser-init vectorstore (combined_mkdocs.md -> vectorstore_init/)"
	@echo "                        Override source with INIT_MD=/path/to/combined_mkdocs.md"
	@echo "  make ingest-all     - Build all four vectorstores"
	@echo ""
	@echo "Build Docker Images:"
	@echo "  make build-core    - Build core LASER Docker image"
	@echo "  make build-measles - Build measles Docker image"
	@echo "  make build-generic - Build laser-generic Docker image"
	@echo "  make build-init    - Build laser-init Docker image"
	@echo "  make build-all     - Build all four images"
	@echo ""
	@echo "Push to Registry (requires TAG=vX.X.Xx):"
	@echo "  make push-core     TAG=v0.4.7a  - Tag and push jenner-mcp to registry"
	@echo "  make push-measles  TAG=v0.4.6e  - Tag and push jenner-measles-mcp to registry"
	@echo "  make push-generic  TAG=v0.1.0a  - Tag and push jenner-generic-mcp to registry"
	@echo "  make push-init     TAG=v0.1.0a  - Tag and push jenner-init-mcp to registry"
	@echo ""
	@echo "Run Servers (Docker daemons):"
	@echo "  make run-core      - Start jenner-mcp daemon (default port: $(PORT_CORE))"
	@echo "  make run-measles   - Start jenner-measles-mcp daemon (default port: $(PORT_MEASLES))"
	@echo "  make run-generic   - Start jenner-generic-mcp daemon (default port: $(PORT_GENERIC))"
	@echo "  make run-init      - Start jenner-init-mcp daemon (default port: $(PORT_INIT))"
	@echo "  make run-all       - Start all four daemons"
	@echo ""
	@echo "Stop Servers:"
	@echo "  make stop-core     - Stop jenner-mcp container"
	@echo "  make stop-measles  - Stop jenner-measles-mcp container"
	@echo "  make stop-generic  - Stop jenner-generic-mcp container"
	@echo "  make stop-init     - Stop jenner-init-mcp container"
	@echo "  make stop-all      - Stop all containers"
	@echo ""
	@echo "Status & Logs:"
	@echo "  make status        - Show running container status"
	@echo "  make logs-core     - Tail logs for jenner-mcp"
	@echo "  make logs-measles  - Tail logs for jenner-measles-mcp"
	@echo "  make logs-generic  - Tail logs for jenner-generic-mcp"
	@echo "  make logs-init     - Tail logs for jenner-init-mcp"
	@echo ""
	@echo "Run Test Suite (parallel 20-prompt runner):"
	@echo "  make test-measles                            - Measles suite vs jenner-measles-mcp (port $(PORT_MEASLES))"
	@echo "  make test-core                               - Core suite vs jenner-mcp (port $(PORT_CORE))"
	@echo "  make test-generic                            - Generic suite vs jenner-generic-mcp (port $(PORT_GENERIC))"
	@echo "  make test-init                               - Init 5-prompt smoke suite vs jenner-init-mcp (port $(PORT_INIT))"
	@echo "  make check-init-static                       - Static architectural checks on latest init output (no server needed)"
	@echo "  make test-{measles,core,generic,init} LABEL=<name> - Tag the run"
	@echo "  make test-{measles,core,generic,init} PROMPTS=p16  - Run a subset (comma-sep, e.g. p14,p18)"
	@echo "  make test-{measles,core,generic,init} SERVER=<url> - Point at a deployed tier (beta/prod/etc.)"
	@echo "  make test-suite SERVER=<url>                 - Generic — override MCP endpoint, default suite-dir"
	@echo "  make test-suite-ci                           - Generic, with --no-tui for CI / scripts"
	@echo "  make test-venv                               - Build the test-runner venv (auto-built on demand)"
	@echo "  make test-venv-refresh                       - Rebuild test venv with latest laser-measles from PyPI"
	@echo "                                                 (use after a new laser-measles release)"
	@echo "  LASER_MEASLES_VERSION=<x.y.z>                - Pin the test venv to a specific laser-measles release"
	@echo ""
	@echo "Register MCP Servers with Claude Code:"
	@echo "  make register-local                          - Register local (alpha) Docker servers"
	@echo "  make register-beta                           - Register AKS beta servers (suffixed -beta)"
	@echo "  make register-prod                           - Register AKS prod servers (TLS for measles)"
	@echo ""
	@echo "Port Configuration:"
	@echo "  make run-core PORT_CORE=8000       - Override core port"
	@echo "  make run-measles PORT_MEASLES=8001 - Override measles port"
	@echo "  make run-generic PORT_GENERIC=8002 - Override generic port"
	@echo "  make run-init    PORT_INIT=8003    - Override init port"
	@echo "  Or set in .env: PORT_CORE=9765, PORT_MEASLES=9766, PORT_GENERIC=9767, PORT_INIT=9768"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean         - Remove vectorstore directories"
	@echo "  make clean-all     - Remove vectorstores + venv"
	@echo ""
	@echo "Current Configuration:"
	@echo "  jenner-mcp:         http://localhost:$(PORT_CORE) (core LASER)"
	@echo "  jenner-measles-mcp: http://localhost:$(PORT_MEASLES) (measles-specific)"
	@echo "  jenner-generic-mcp: http://localhost:$(PORT_GENERIC) (laser-generic)"
	@echo "  jenner-init-mcp:    http://localhost:$(PORT_INIT) (laser-init)"

# Create virtual environment
venv:
	@echo "Creating virtual environment with $(PYTHON)..."
	$(PYTHON) -m venv $(VENV)
	@echo "Virtual environment created at $(VENV)/"
	@echo "Upgrading pip..."
	$(PIP) install --upgrade pip
	@echo "Done! Run 'make install' to install dependencies."

# Install dependencies
install:
	@if [ ! -d "$(VENV)" ]; then \
		echo "Virtual environment not found. Run 'make venv' first."; \
		exit 1; \
	fi
	@echo "Installing dependencies from requirements.txt..."
	$(PIP) install -r requirements.txt
	@echo "Dependencies installed successfully."

# Combined setup
setup: venv install
	@echo ""
	@echo "Setup complete! Next steps:"
	@echo "  1. Ensure .env file contains: OPENAI_API_KEY=your_key_here"
	@echo "  2. Run 'make ingest-all' to build vectorstores"
	@echo "  3. Run 'make run-core' or 'make run-measles' to start servers"

# Build ingest Docker image (shared for both ingest targets)
_build-ingest-image:
	@echo "Building ingest Docker image..."
	docker build -f Dockerfile.ingest -t laser-ingest .

# Build core LASER vectorstore
ingest-core: _build-ingest-image
	@echo "Building core LASER vectorstore (laser.pdf)..."
	@if [ ! -f "laser.pdf" ]; then \
		echo "ERROR: laser.pdf not found!"; \
		exit 1; \
	fi
	docker run --rm \
		--env-file .env \
		-v "$(CURDIR)/laser.pdf:/app/laser.pdf:ro" \
		-v "$(CURDIR)/vectorstore:/app/vectorstore" \
		laser-ingest python ingest.py laser.pdf vectorstore
	@echo "Core vectorstore built at vectorstore/"

# Build measles vectorstore from the laser-measles documentation PDF.
# Usage:
#   make ingest-measles                              # uses ./laser-measles.pdf
#   make ingest-measles MEASLES_PDF=/path/to.pdf
# The docs version is extracted automatically from the PDF cover ("Release X.Y.Z").
ingest-measles: _build-ingest-image
	@echo "Building measles vectorstore from: $(MEASLES_PDF)"
	@if [ ! -f "$(MEASLES_PDF)" ]; then \
		echo "ERROR: $(MEASLES_PDF) not found."; \
		echo "       Place laser-measles.pdf here, or pass MEASLES_PDF=<path>."; \
		exit 1; \
	fi
	docker run --rm \
		--env-file .env \
		-v "$(abspath $(MEASLES_PDF)):/app/laser-measles.pdf:ro" \
		-v "$(CURDIR)/vectorstore_measles:/app/vectorstore_measles" \
		laser-ingest python ingest.py laser-measles.pdf vectorstore_measles
	@echo "Measles vectorstore built at vectorstore_measles/"

# Build laser-generic vectorstore from the combined markdown docs.
# Source: the laser-generic docs build (header "**laser-generic version: X.Y.Z**").
# Usage:
#   make ingest-generic                              # uses ./laser-generic.md
#   make ingest-generic GENERIC_MD=/path/to.md
# The docs version is extracted automatically from the header in the markdown.
ingest-generic: _build-ingest-image
	@echo "Building laser-generic vectorstore from: $(GENERIC_MD)"
	@if [ ! -f "$(GENERIC_MD)" ]; then \
		echo "ERROR: $(GENERIC_MD) not found."; \
		echo "       Place laser-generic.md here, or pass GENERIC_MD=<path>."; \
		exit 1; \
	fi
	docker run --rm \
		--env-file .env \
		-v "$(abspath $(GENERIC_MD)):/app/laser-generic.md:ro" \
		-v "$(CURDIR)/vectorstore_generic:/app/vectorstore_generic" \
		laser-ingest python ingest.py laser-generic.md vectorstore_generic
	@echo "laser-generic vectorstore built at vectorstore_generic/"

# Build laser-init vectorstore from the combined markdown docs.
# Source: the laser-init `make docs-jenner` output (feat/geodata-services branch).
# Usage:
#   make ingest-init                              # uses ../laser-init/dist/combined_mkdocs.md
#   make ingest-init INIT_MD=/path/to/combined_mkdocs.md
ingest-init: _build-ingest-image
	@echo "Building laser-init vectorstore from: $(INIT_MD)"
	@if [ ! -f "$(INIT_MD)" ]; then \
		echo "ERROR: $(INIT_MD) not found."; \
		echo "       Run 'make docs-jenner' in laser-init first,"; \
		echo "       then re-run make ingest-init (or pass INIT_MD=<path>)."; \
		exit 1; \
	fi
	docker run --rm \
		--env-file .env \
		-v "$(abspath $(INIT_MD)):/app/combined_mkdocs.md:ro" \
		-v "$(CURDIR)/vectorstore_init:/app/vectorstore_init" \
		laser-ingest python ingest.py combined_mkdocs.md vectorstore_init
	@echo "laser-init vectorstore built at vectorstore_init/"

# Build all four vectorstores
ingest-all: ingest-core ingest-measles ingest-generic ingest-init
	@echo ""
	@echo "All vectorstores built successfully!"

# Build Docker images
build-core:
	@echo "Building core LASER Docker image..."
	$(eval _SHA := $(shell git rev-parse --short HEAD 2>/dev/null || echo "unknown"))
	docker compose build \
		--build-arg SERVER_VERSION=$(_SHA) \
		laser-mcp
	docker tag jenner-mcp:latest jenner-mcp:$(_SHA)
	@echo "Core image built: jenner-mcp:latest  jenner-mcp:$(_SHA)"

build-measles:
	@echo "Building measles Docker image..."
	docker compose build \
		--build-arg SERVER_VERSION=$(shell git rev-parse --short HEAD 2>/dev/null || echo "unknown") \
		jenner-measles-mcp
	@echo "Measles image built (SERVER_VERSION=$(shell git rev-parse --short HEAD 2>/dev/null || echo unknown))."

build-generic:
	@echo "Building laser-generic Docker image..."
	docker compose build \
		--build-arg SERVER_VERSION=$(shell git rev-parse --short HEAD 2>/dev/null || echo "unknown") \
		jenner-generic-mcp
	@echo "laser-generic image built (SERVER_VERSION=$(shell git rev-parse --short HEAD 2>/dev/null || echo unknown))."

build-init:
	@echo "Building laser-init Docker image..."
	docker compose build \
		--build-arg SERVER_VERSION=$(shell git rev-parse --short HEAD 2>/dev/null || echo "unknown") \
		jenner-init-mcp
	@echo "laser-init image built (SERVER_VERSION=$(shell git rev-parse --short HEAD 2>/dev/null || echo unknown))."

build-all: build-core build-measles build-generic build-init
	@echo "All images built."

# Push images to registry
# Usage: make push-core TAG=v0.4.7a   make push-measles TAG=v0.4.6e
REGISTRY ?= idm-docker-staging.packages.idmod.org

push-core:
	@if [ -z "$(TAG)" ]; then echo "ERROR: TAG is required. Usage: make push-core TAG=v0.4.7a"; exit 1; fi
	docker tag jenner-mcp:latest $(REGISTRY)/jenner-mcp:$(TAG)
	docker push $(REGISTRY)/jenner-mcp:$(TAG)
	@echo "Pushed $(REGISTRY)/jenner-mcp:$(TAG)"

push-measles:
	@if [ -z "$(TAG)" ]; then echo "ERROR: TAG is required. Usage: make push-measles TAG=v0.4.6e"; exit 1; fi
	docker tag jenner-measles-mcp:latest $(REGISTRY)/jenner-measles-mcp:$(TAG)
	docker push $(REGISTRY)/jenner-measles-mcp:$(TAG)
	@echo "Pushed $(REGISTRY)/jenner-measles-mcp:$(TAG)"

push-generic:
	@if [ -z "$(TAG)" ]; then echo "ERROR: TAG is required. Usage: make push-generic TAG=v0.1.0a"; exit 1; fi
	docker tag jenner-generic-mcp:latest $(REGISTRY)/jenner-generic-mcp:$(TAG)
	docker push $(REGISTRY)/jenner-generic-mcp:$(TAG)
	@echo "Pushed $(REGISTRY)/jenner-generic-mcp:$(TAG)"

push-init:
	@if [ -z "$(TAG)" ]; then echo "ERROR: TAG is required. Usage: make push-init TAG=v0.1.0a"; exit 1; fi
	docker tag jenner-init-mcp:latest $(REGISTRY)/jenner-init-mcp:$(TAG)
	docker push $(REGISTRY)/jenner-init-mcp:$(TAG)
	@echo "Pushed $(REGISTRY)/jenner-init-mcp:$(TAG)"

# Run MCP servers as Docker daemons
_check-env:
	@if [ ! -f ".env" ] || ! grep -q "OPENAI_API_KEY" .env; then \
		echo "ERROR: .env file missing or OPENAI_API_KEY not set."; \
		exit 1; \
	fi

run-core: _check-env
	@if [ ! -d "vectorstore" ]; then \
		echo "ERROR: vectorstore/ not found. Run 'make ingest-core' first."; \
		exit 1; \
	fi
	@echo "Starting jenner-mcp daemon on port $(PORT_CORE)..."
	PORT_CORE=$(PORT_CORE) docker compose up -d laser-mcp
	@echo "jenner-mcp running. Logs: make logs-core"

run-measles: _check-env
	@if [ ! -d "vectorstore_measles" ]; then \
		echo "ERROR: vectorstore_measles/ not found. Run 'make ingest-measles' first."; \
		exit 1; \
	fi
	@echo "Starting jenner-measles-mcp daemon on port $(PORT_MEASLES)..."
	PORT_MEASLES=$(PORT_MEASLES) docker compose up -d jenner-measles-mcp
	@echo "jenner-measles-mcp running. Logs: make logs-measles"

run-generic: _check-env
	@if [ ! -d "vectorstore_generic" ]; then \
		echo "ERROR: vectorstore_generic/ not found. Run 'make ingest-generic' first."; \
		exit 1; \
	fi
	@echo "Starting jenner-generic-mcp daemon on port $(PORT_GENERIC)..."
	PORT_GENERIC=$(PORT_GENERIC) docker compose up -d jenner-generic-mcp
	@echo "jenner-generic-mcp running. Logs: make logs-generic"

run-init: _check-env
	@if [ ! -d "vectorstore_init" ]; then \
		echo "ERROR: vectorstore_init/ not found. Run 'make ingest-init' first."; \
		exit 1; \
	fi
	@echo "Starting jenner-init-mcp daemon on port $(PORT_INIT)..."
	PORT_INIT=$(PORT_INIT) docker compose up -d jenner-init-mcp
	@echo "jenner-init-mcp running. Logs: make logs-init"

run-all: _check-env
	@echo "Starting all MCP daemons..."
	PORT_CORE=$(PORT_CORE) PORT_MEASLES=$(PORT_MEASLES) PORT_GENERIC=$(PORT_GENERIC) PORT_INIT=$(PORT_INIT) docker compose up -d
	@echo "All services running."

# Stop containers
stop-core:
	@echo "Stopping jenner-mcp..."
	docker compose stop laser-mcp
	docker compose rm -f laser-mcp

stop-measles:
	@echo "Stopping jenner-measles-mcp..."
	docker compose stop jenner-measles-mcp
	docker compose rm -f jenner-measles-mcp

stop-generic:
	@echo "Stopping jenner-generic-mcp..."
	docker compose stop jenner-generic-mcp
	docker compose rm -f jenner-generic-mcp

stop-init:
	@echo "Stopping jenner-init-mcp..."
	docker compose stop jenner-init-mcp
	docker compose rm -f jenner-init-mcp

stop-all:
	@echo "Stopping all MCP services..."
	docker compose down

# Check daemon status
status:
	docker compose ps

# Tail logs
logs-core:
	docker compose logs -f laser-mcp

logs-measles:
	docker compose logs -f jenner-measles-mcp

logs-generic:
	docker compose logs -f jenner-generic-mcp

logs-init:
	docker compose logs -f jenner-init-mcp

# Run the 20-prompt parallel test suite against an MCP endpoint.
# Defaults to the local measles server (http://localhost:$(PORT_MEASLES)/mcp).
# Usage:
#   make test-suite                                     # local measles at default port
#   make test-suite SERVER=http://4.155.180.84/mcp      # remote beta
#   make test-suite LABEL=PRE-PROD-CHECK                # custom run label
#
# SERVER deliberately has no global default — each target supplies its own via
# $(or $(SERVER),...) so an unset SERVER routes test-core to the core port,
# test-measles to the measles port, and test-suite to the measles port (the
# historic behavior). A global SERVER ?= ... would override all three.
LABEL  ?= LOCAL-RUN
PARALLEL ?= 10
# Optional: comma-separated subset, e.g. PROMPTS=p16 or PROMPTS=p14,p18
PROMPTS ?=
# Quoted so a value with spaces or shell metacharacters reaches argparse intact.
# --prompts itself is a plain comma-separated label list (validated by the
# runner), so quoting the whole flag is safe.
_PROMPTS_FLAG := $(if $(PROMPTS),--prompts "$(PROMPTS)",)

# ── Test-runner venv ─────────────────────────────────────────────────────────
# The test runner spawns generated Python scripts that import laser.measles
# (and transitively laser.core). The laser-mcp ./venv has the *server* deps
# but not the model code, so the runner needs its own interpreter. We build
# one under $(TEST_VENV) lazily via a sentinel file — `make test-measles`
# (and friends) will create it on first use and reuse it afterwards.
#
# Override LASER_MEASLES_VERSION=<version> on the command line to pin a
# specific docs-build version; default empty installs the latest PyPI
# release. `make test-venv-refresh` blows it away and rebuilds (use after
# a new laser-measles release).
$(TEST_VENV)/.installed:
	@echo "Creating test venv at $(TEST_VENV) (Python: $(PYTHON))..."
	$(PYTHON) -m venv $(TEST_VENV)
	@$(TEST_VENV)/bin/pip install --upgrade --quiet pip
	@echo "Installing laser-measles$(if $(LASER_MEASLES_VERSION),==$(LASER_MEASLES_VERSION), (latest from PyPI)) + mcp client..."
	$(TEST_VENV)/bin/pip install --upgrade --quiet \
		laser-measles$(if $(LASER_MEASLES_VERSION),==$(LASER_MEASLES_VERSION),) \
		mcp
	@$(TEST_VENV_PYTHON) -c "import laser.measles; print(f'  installed: laser-measles=={laser.measles.__version__}')"
	@touch $@
	@echo "Test venv ready. Override the interpreter with PYTHON=<path> on any test-* target."

test-venv: $(TEST_VENV)/.installed
	@echo "Test venv up-to-date: $(TEST_VENV)"

# Force a fresh rebuild (e.g. after a new laser-measles release on PyPI).
test-venv-refresh:
	rm -rf $(TEST_VENV)
	$(MAKE) test-venv

test-suite: private PYTHON := $(TEST_VENV_PYTHON)
test-suite: $(TEST_VENV)/.installed
	@echo "Running parallel prompt suite"
	@echo "  server:   $(or $(SERVER),http://localhost:$(PORT_MEASLES)/mcp)"
	@echo "  label:    $(LABEL)"
	@echo "  parallel: $(PARALLEL)"
	@echo "  prompts:  $(if $(PROMPTS),$(PROMPTS),(all))"
	@echo "  python:   $(PYTHON)"
	"$(PYTHON)" tests/parallel_test_runner.py --python "$(PYTHON)" --server "$(or $(SERVER),http://localhost:$(PORT_MEASLES)/mcp)" --label "$(LABEL)" --parallel "$(PARALLEL)" $(_PROMPTS_FLAG)

# Same as test-suite but force the plain log output (no TUI). Use in CI / scripts.
test-suite-ci: private PYTHON := $(TEST_VENV_PYTHON)
test-suite-ci: $(TEST_VENV)/.installed
	"$(PYTHON)" tests/parallel_test_runner.py --python "$(PYTHON)" --server "$(or $(SERVER),http://localhost:$(PORT_MEASLES)/mcp)" --label "$(LABEL)" --parallel "$(PARALLEL)" --no-tui $(_PROMPTS_FLAG)

# ── Suite-specific wrappers ───────────────────────────────────────────────────
# Pin the suite-dir, server, and label so you can just `make test-measles` or
# `make test-core` without remembering ports or paths. Defaults target the
# local Docker servers; override SERVER on the command line to point at any
# deployed tier:
#
#   make test-core    SERVER=http://48.192.48.32/mcp   LABEL=core-beta
#   make test-core    SERVER=http://172.193.178.78/mcp LABEL=core-prod
#   make test-measles SERVER=http://4.155.180.84/mcp   LABEL=measles-beta
#   make test-measles SERVER=https://jenner-laser-ingress.westus2.cloudapp.azure.com/mcp LABEL=measles-prod
#
# See README.md "Connecting to the deployed services" for the current IPs.
# Also override LABEL to tag a run (e.g. `make test-core LABEL=post-rename`).
test-measles: private PYTHON := $(TEST_VENV_PYTHON)
test-measles: $(TEST_VENV)/.installed
	@echo "Running measles suite against $(or $(SERVER),http://localhost:$(PORT_MEASLES)/mcp)"
	@echo "  python:   $(PYTHON)"
	"$(PYTHON)" tests/parallel_test_runner.py \
		--python "$(PYTHON)" \
		--server "$(or $(SERVER),http://localhost:$(PORT_MEASLES)/mcp)" \
		--suite-dir tests/prompt_test_suite_measles \
		--label "$(LABEL)" \
		--parallel "$(PARALLEL)" \
		$(_PROMPTS_FLAG)

# The runner warns-and-proceeds on patch/minor docs↔install mismatches, so no
# --force needed here as long as we stay within the same major version.
test-core:
	@echo "Running core suite against $(or $(SERVER),http://localhost:$(PORT_CORE)/mcp)"
	"$(PYTHON)" tests/parallel_test_runner.py \
		--python "$(PYTHON)" \
		--server "$(or $(SERVER),http://localhost:$(PORT_CORE)/mcp)" \
		--suite-dir tests/prompt_test_suite_core \
		--label "$(LABEL)" \
		--parallel "$(PARALLEL)" \
		$(_PROMPTS_FLAG)

test-generic:
	@echo "Running laser-generic suite against jenner-generic-mcp (port $(PORT_GENERIC))"
	"$(PYTHON)" tests/parallel_test_runner.py \
		--python "$(PYTHON)" \
		--server "$(or $(SERVER),http://localhost:$(PORT_GENERIC)/mcp)" \
		--suite-dir tests/prompt_test_suite_generic \
		--label "$(LABEL)" \
		--parallel "$(PARALLEL)" \
		$(_PROMPTS_FLAG)

# Init suite is a 5-prompt smoke set. The parallel runner captures generated
# code + execution stdout, but its built-in validator only fires on exit-0
# and init prompts need running microservices to execute. Use
# `make check-init-static` to run text-based architectural checks against the
# generated .py files regardless of whether execution succeeded — see
# tests/prompt_test_suite_init/README.md.
test-init:
	@echo "Running laser-init smoke suite against jenner-init-mcp (port $(PORT_INIT))"
	"$(PYTHON)" tests/parallel_test_runner.py \
		--python "$(PYTHON)" \
		--server "$(or $(SERVER),http://localhost:$(PORT_INIT)/mcp)" \
		--suite-dir tests/prompt_test_suite_init \
		--label "$(LABEL)" \
		--parallel "$(PARALLEL)" \
		$(_PROMPTS_FLAG)

# Static architectural checks on the generated init code. Run after
# `make test-init`; auto-discovers the most recent output directory.
check-init-static:
	@echo "Running static checks against latest jenner-init-mcp output..."
	"$(PYTHON)" tests/prompt_test_suite_init/run_static_checks.py

# ── Register MCP servers with Claude Code ─────────────────────────────────────
# Pinned URLs match the table in README.md "Connecting to the deployed services".
# Re-run kubectl get svc -n laser-ai if you suspect an IP has rotated.
register-local:
	@echo "Registering local (alpha-tier) MCP servers with Claude Code..."
	claude mcp add jenner-mcp --transport http "http://localhost:$(PORT_CORE)/mcp"
	claude mcp add jenner-measles-mcp --transport http "http://localhost:$(PORT_MEASLES)/mcp"
	claude mcp add jenner-generic-mcp --transport http "http://localhost:$(PORT_GENERIC)/mcp"
	claude mcp add jenner-init-mcp --transport http "http://localhost:$(PORT_INIT)/mcp"

register-beta:
	@echo "Registering beta-tier MCP servers (AKS) with Claude Code..."
	claude mcp add jenner-mcp-beta --transport http "http://48.192.48.32/mcp"
	claude mcp add jenner-measles-mcp-beta --transport http "http://4.155.180.84/mcp"

register-prod:
	@echo "Registering prod-tier MCP servers (AKS) with Claude Code..."
	claude mcp add jenner-mcp-prod --transport http "http://172.193.178.78/mcp"
	claude mcp add jenner-measles-mcp-prod --transport http "https://jenner-laser-ingress.westus2.cloudapp.azure.com/mcp"

# Clean vectorstores
clean:
	@echo "Removing vectorstore directories..."
	rm -rf vectorstore vectorstore_measles vectorstore_generic vectorstore_init
	@echo "Vectorstores removed."

# Clean everything including venv
clean-all: clean
	@echo "Removing virtual environment..."
	rm -rf $(VENV)
	@echo "All cleaned up!"
