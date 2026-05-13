.PHONY: help venv install setup ingest-core ingest-measles ingest-measles-alpha ingest-all \
        build-core build-measles build-all \
        push-core push-measles \
        run-core run-measles run-measles-alpha run-all \
        stop-core stop-measles stop-measles-alpha stop-all \
        status logs-core logs-measles logs-measles-alpha \
        test-suite test-suite-ci \
        clean clean-all _build-ingest-image

# Path to the combined markdown produced by laser-measles `make docs-jenner`
# Override on the command line: make ingest-measles COMBINED_MD=/path/to/combined_mkdocs.md
COMBINED_MD ?= combined_mkdocs.md

# Python and virtual environment settings
PYTHON := python3.11
VENV := venv
VENV_BIN := $(VENV)/bin
PIP := $(VENV_BIN)/pip
PYTHON_VENV := $(VENV_BIN)/python

# Port configuration (can be overridden: make run-core PORT_CORE=8000)
PORT_CORE ?= 9765
PORT_MEASLES ?= 9766
PORT_MEASLES_ALPHA ?= 9767

# Source for the alpha ingest (new mkdocs layout from laser-measles dist).
# By default uses combined_mkdocs.alpha.md (a copy of dist/combined_mkdocs.md
# from the laser-measles repo). Override with:
#   make ingest-measles-alpha COMBINED_MD_ALPHA=/path/to/combined_mkdocs.md
COMBINED_MD_ALPHA ?= combined_mkdocs.alpha.md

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
	@echo "  make ingest-measles - Build measles vectorstore (combined_mkdocs.md -> vectorstore_measles/)"
	@echo "                        Source: run 'make docs-jenner' in laser-measles, then pass"
	@echo "                        COMBINED_MD=/path/to/dist/combined_mkdocs.md"
	@echo "  make ingest-all     - Build both vectorstores"
	@echo ""
	@echo "Build Docker Images:"
	@echo "  make build-core    - Build core LASER Docker image"
	@echo "  make build-measles - Build measles Docker image"
	@echo "  make build-all     - Build both images"
	@echo ""
	@echo "Push to Registry (requires TAG=vX.X.Xx):"
	@echo "  make push-core     TAG=v0.4.7a  - Tag and push jenner-mcp to registry"
	@echo "  make push-measles  TAG=v0.4.6e  - Tag and push jenner-measles-mcp to registry"
	@echo ""
	@echo "Run Servers (Docker daemons):"
	@echo "  make run-core      - Start jenner-mcp daemon (default port: $(PORT_CORE))"
	@echo "  make run-measles   - Start jenner-measles-mcp daemon (default port: $(PORT_MEASLES))"
	@echo "  make run-all       - Start both daemons"
	@echo ""
	@echo "Stop Servers:"
	@echo "  make stop-core     - Stop jenner-mcp container"
	@echo "  make stop-measles  - Stop jenner-measles-mcp container"
	@echo "  make stop-all      - Stop both containers"
	@echo ""
	@echo "Status & Logs:"
	@echo "  make status        - Show running container status"
	@echo "  make logs-core     - Tail logs for jenner-mcp"
	@echo "  make logs-measles  - Tail logs for jenner-measles-mcp"
	@echo ""
	@echo "Run Test Suite (parallel 20-prompt runner):"
	@echo "  make test-suite                              - Run against local alpha (default)"
	@echo "  make test-suite SERVER=<url>                 - Override MCP endpoint"
	@echo "  make test-suite LABEL=<name>                 - Custom run label"
	@echo "  make test-suite-ci                           - Same, with --no-tui for CI / scripts"
	@echo ""
	@echo "Port Configuration:"
	@echo "  make run-core PORT_CORE=8000       - Override core port"
	@echo "  make run-measles PORT_MEASLES=8001 - Override measles port"
	@echo "  Or set in .env: PORT_CORE=9765, PORT_MEASLES=9766"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean         - Remove vectorstore directories"
	@echo "  make clean-all     - Remove vectorstores + venv"
	@echo ""
	@echo "Current Configuration:"
	@echo "  jenner-mcp:         http://localhost:$(PORT_CORE) (core LASER)"
	@echo "  jenner-measles-mcp: http://localhost:$(PORT_MEASLES) (measles-specific)"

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

# Build measles vectorstore from combined markdown
# Source: dist/combined_mkdocs.md produced by laser-measles `make docs-jenner`
# Usage:
#   make ingest-measles                                          # uses ./combined_mkdocs.md
#   make ingest-measles COMBINED_MD=/path/to/combined_mkdocs.md
# The docs version is extracted automatically from the header in combined_mkdocs.md.
ingest-measles: _build-ingest-image
	@echo "Building measles vectorstore from: $(COMBINED_MD)"
	@if [ ! -f "$(COMBINED_MD)" ]; then \
		echo "ERROR: $(COMBINED_MD) not found."; \
		echo "       Run 'make docs-jenner' in the laser-measles repo first,"; \
		echo "       then copy or symlink dist/combined_mkdocs.md here (or pass COMBINED_MD=<path>)."; \
		exit 1; \
	fi
	docker run --rm \
		--env-file .env \
		-v "$(abspath $(COMBINED_MD)):/app/combined_mkdocs.md:ro" \
		-v "$(CURDIR)/vectorstore_measles:/app/vectorstore_measles" \
		laser-ingest python ingest.py combined_mkdocs.md vectorstore_measles
	@echo "Measles vectorstore built at vectorstore_measles/"

# Build measles ALPHA vectorstore from the new mkdocs layout (laser-measles 0.11.2+).
# Source: combined_mkdocs.alpha.md (or override via COMBINED_MD_ALPHA=/path)
ingest-measles-alpha: _build-ingest-image
	@echo "Building measles ALPHA vectorstore from: $(COMBINED_MD_ALPHA)"
	@if [ ! -f "$(COMBINED_MD_ALPHA)" ]; then \
		echo "ERROR: $(COMBINED_MD_ALPHA) not found."; \
		exit 1; \
	fi
	docker run --rm \
		--env-file .env \
		-v "$(abspath $(COMBINED_MD_ALPHA)):/app/combined_mkdocs.alpha.md:ro" \
		-v "$(CURDIR)/vectorstore_measles_alpha:/app/vectorstore_measles_alpha" \
		laser-ingest python ingest.py combined_mkdocs.alpha.md vectorstore_measles_alpha
	@echo "Measles ALPHA vectorstore built at vectorstore_measles_alpha/"

# Build all vectorstores: core + measles (prod) + measles alpha.
# ingest-measles-alpha is skipped only if its source markdown is missing,
# so contributors who haven't pulled the alpha combined_mkdocs.md don't
# get a confusing failure on `make ingest-all`.
ingest-all: ingest-core ingest-measles
	@if [ -f "$(COMBINED_MD_ALPHA)" ]; then \
		$(MAKE) ingest-measles-alpha; \
	else \
		echo "Skipping ingest-measles-alpha: $(COMBINED_MD_ALPHA) not found."; \
		echo "Run 'make ingest-measles-alpha COMBINED_MD_ALPHA=<path>' to build it."; \
	fi
	@echo ""
	@echo "All vectorstores built (core + measles + alpha if source was present)."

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

build-all: build-core build-measles
	@echo "Both images built."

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

run-measles-alpha: _check-env
	@if [ ! -d "vectorstore_measles_alpha" ]; then \
		echo "ERROR: vectorstore_measles_alpha/ not found. Run 'make ingest-measles-alpha' first."; \
		exit 1; \
	fi
	@echo "Starting jenner-measles-mcp-alpha daemon on port $(PORT_MEASLES_ALPHA)..."
	PORT_MEASLES_ALPHA=$(PORT_MEASLES_ALPHA) docker compose up -d jenner-measles-mcp-alpha
	@echo "jenner-measles-mcp-alpha running on port $(PORT_MEASLES_ALPHA). Logs: make logs-measles-alpha"

run-all: _check-env
	@echo "Starting prod MCP daemons (core + measles)..."
	@echo "  Alpha (jenner-measles-mcp-alpha) is intentionally NOT started here —"
	@echo "  it's opt-in via 'make run-measles-alpha' since it requires a"
	@echo "  separately-built vectorstore_measles_alpha/."
	PORT_CORE=$(PORT_CORE) PORT_MEASLES=$(PORT_MEASLES) docker compose up -d laser-mcp jenner-measles-mcp
	@echo "All prod services running."

# Stop containers
stop-core:
	@echo "Stopping jenner-mcp..."
	docker compose stop laser-mcp
	docker compose rm -f laser-mcp

stop-measles:
	@echo "Stopping jenner-measles-mcp..."
	docker compose stop jenner-measles-mcp
	docker compose rm -f jenner-measles-mcp

stop-measles-alpha:
	@echo "Stopping jenner-measles-mcp-alpha..."
	docker compose stop jenner-measles-mcp-alpha
	docker compose rm -f jenner-measles-mcp-alpha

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

logs-measles-alpha:
	docker compose logs -f jenner-measles-mcp-alpha

# Run the 20-prompt parallel test suite against an MCP endpoint.
# Defaults to local alpha (http://localhost:9767/mcp).
# Usage:
#   make test-suite                                     # alpha at default port
#   make test-suite SERVER=http://4.155.180.84/mcp      # remote beta
#   make test-suite LABEL=PRE-PROD-CHECK                # custom run label
SERVER ?= http://localhost:$(PORT_MEASLES_ALPHA)/mcp
LABEL  ?= INTEGRATION-RUN
PARALLEL ?= 10

test-suite:
	@echo "Running 20-prompt parallel suite"
	@echo "  server:   $(SERVER)"
	@echo "  label:    $(LABEL)"
	@echo "  parallel: $(PARALLEL)"
	$(PYTHON) tests/parallel_test_runner.py --server $(SERVER) --label $(LABEL) --parallel $(PARALLEL)

# Same as test-suite but force the plain log output (no TUI). Use in CI / scripts.
test-suite-ci:
	$(PYTHON) tests/parallel_test_runner.py --server $(SERVER) --label $(LABEL) --parallel $(PARALLEL) --no-tui

# Clean vectorstores
clean:
	@echo "Removing vectorstore directories..."
	rm -rf vectorstore vectorstore_measles vectorstore_measles_alpha
	@echo "Vectorstores removed."

# Clean everything including venv
clean-all: clean
	@echo "Removing virtual environment..."
	rm -rf $(VENV)
	@echo "All cleaned up!"
