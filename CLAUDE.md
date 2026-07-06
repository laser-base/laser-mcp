# LASER MCP Project - Context & Status

**Last Updated**: 2026-06-04
**Project**: LASER MCP Server with RAG-powered Modeling Assistant

## Server Architecture (current)

Three independent RAG MCP servers, each indexing its **own** documentation
source. They follow the same pattern (a `main_*.py` loading a per-server FAISS
vectorstore, exposing `search` / `generate_code` / `version_info`, served on
container port 8000).

| Server | Port | Module | Vectorstore | Doc source | Package generated |
|--------|------|--------|-------------|------------|-------------------|
| `jenner-mcp` (core) | 9765 | `main.py` | `vectorstore/` | `laser.pdf` | `laser-core` (`laser.core`) |
| `jenner-measles-mcp` | 9766 | `main_measles.py` | `vectorstore_measles/` | `laser-measles.pdf` | `laser-measles` (`laser.measles`) |
| `jenner-generic-mcp` | 9767 | `main_generic.py` | `vectorstore_generic/` | `laser-generic.md` | `laser-generic` (`laser.generic`) |

**laser-generic and laser-measles are distinct projects** — do not conflate
them. laser-generic code imports `laser.generic.*` (Model, per-disease modules
`SI`/`SIR`/`SEIR`, `vitaldynamics`, `importation`, `immunization`, `utils`); it
has **no** `StateTracker` or `ResultsWriter` (those are laser-measles). The
generic server's system prompt enforces `laser.generic` imports and forbids
`laser.measles`.

**MCP tools** (per server): `mcp__<server>__search`, `mcp__<server>__generate_code`,
and `version_info`. Register with:
`claude mcp add jenner-generic-mcp --transport http "http://localhost:9767/mcp"`.

**Build/run/test:** `make ingest-{core,measles,generic}`, `make run-{...}` /
`make run-all`, `make test-{core,measles,generic}`. Test suites live in
`tests/prompt_test_suite_{core,measles,generic}/`. The generic suite is
currently smoke-only (6 prompts); see `GENERIC_SUPPORT_PLAN.md` for the
implementation record and the deferred full-20 roadmap.

> Note: much of the historical content below predates the three-server layout
> and refers to a single measles-focused setup. Treat the table above as the
> source of truth for server/port/module/source wiring.

## 🎯 LATEST WORK: Spatial Measles Model with Interventions

**Directory**: `spatial_measles_intervention_model/`
**File**: `measles_spatial_with_interventions.py`
**Documentation**: `SPATIAL_MODEL_SUMMARY.md` and `README.md`

### Features Implemented ✅
- **Spatial structure**: 25 nodes in realistic urban-rural grid (207K population)
- **Beautiful visualizations**: Comprehensive dashboards + spatial progression snapshots
- **Vaccination interventions**: Baseline coverage + periodic campaign component
- **Sensitivity analysis**: Tested campaign efficacy from 0% to 95%
- **Migration dynamics**: Gravity model based on populations and distances

### Generated Visualizations
- `measles_baseline_dashboard.png` - Full SEIR dynamics without campaigns
- `measles_baseline_progression.png` - Spatial spread over 8 timepoints
- `measles_campaign_dashboard.png` - Full SEIR dynamics with campaigns
- `measles_campaign_progression.png` - Spatial spread with interventions
- `measles_sensitivity_analysis.png` - Efficacy impact on 3 metrics

### Key Results
- **Baseline attack rate**: 88.2% (high R₀=15 leads to near-complete spread)
- **Campaign impact**: 4.3% reduction in peak infections with 80% efficacy
- **Spatial pattern**: Wave spreading from urban center to all nodes in ~120 days
- **Intervention insight**: High baseline coverage (82%) limits additional gains

### How to Run
```bash
cd /home/jbloedow/LASER/laser-mcp/spatial_measles_intervention_model
source ../venv/bin/activate
python3.11 measles_spatial_with_interventions.py
# Runtime: ~8 minutes (baseline + campaign + sensitivity analysis)
```

## Project Overview

This project implements an MCP (Model Context Protocol) server that provides a RAG (Retrieval-Augmented Generation) system for the LASER disease modeling framework. The MCP server allows Claude to search LASER documentation and generate model code.

### What is LASER?
LASER (Lightweight Agent-based Spatial Epidemic Reasoning) is a framework for building agent-based, spatio-temporal infectious disease models. It uses dataframes where each row represents an agent and columns represent properties (age, location, disease state, etc.).

## Project Structure

```
/home/jbloedow/LASER/laser-mcp/
├── main.py                          # MCP server implementation
├── ingest.py                        # Vector store ingestion script
├── requirements.txt                 # Python dependencies
├── Dockerfile                       # Container configuration
├── .env                            # Environment variables (OPENAI_API_KEY)
├── vectorstore/                    # FAISS vector store (both PDFs)
├── laser.pdf                       # LASER framework documentation
├── laser-measles.pdf              # Measles modeling documentation
├── models/                         # Model implementations
│   ├── measles_metapop.py         # Working SEIR metapopulation model
│   ├── measles_simulation_summary.md
│   └── [various SIR models...]
├── measles_results.csv            # Simulation output data (67 KB)
├── measles_epidemic_curves.png    # Visualization (162 KB)
└── measles_spatiotemporal_heatmap.png  # Heatmap (52 KB)
```

## Current State

### ✅ Completed

1. **MCP Server Running**
   - Container: `laser-mcp-test`
   - Status: Running on port 8000
   - Docker command: `docker ps | grep laser-mcp-test`

2. **Vector Store Updated**
   - Contains both `laser.pdf` and `laser-measles.pdf`
   - 217 documents total, 573 chunks
   - Uses OpenAI embeddings via FAISS

3. **Working Measles Model**
   - File: `models/measles_metapop.py`
   - Type: Metapopulation SEIR model
   - Agents: 500,000
   - Nodes: 10 (urban to rural distribution)
   - Timesteps: 365 days
   - Features: Migration, SEIR compartments, stochastic transmission
   - Status: **Fully functional and tested**

4. **Outputs Generated**
   - CSV data with timestep-by-timestep results
   - Epidemic curve plots
   - Spatiotemporal heatmap
   - Summary documentation

### 🔧 Key Technical Details

#### MCP Server Tools
- `mcp__jenner-mcp__search(query)` - Search measles-specific LASER documentation
- `mcp__jenner-mcp__generate_code(prompt)` - Generate measles model code
- `mcp__jenner-core-mcp__search(query)` - Search general LASER core documentation
- `mcp__jenner-core-mcp__generate_code(prompt)` - Generate general LASER code

#### Ingestion Pipeline
```bash
# Fixed import issue
from langchain_text_splitters import RecursiveCharacterTextSplitter  # ✓

# Run ingestion locally (requires .env with OPENAI_API_KEY)
source venv/bin/activate
python ingest.py

# Copy to container
docker cp vectorstore laser-mcp-test:/app/
docker restart laser-mcp-test
```

#### Environment Setup
```bash
# Virtual environment
source venv/bin/activate

# Required in .env file
OPENAI_API_KEY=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
```

## How to Run Things

### Run the Measles Model
```bash
cd /home/jbloedow/LASER/laser-mcp
source venv/bin/activate
python models/measles_metapop.py
```
**Output**: Creates `measles_results.csv` and two PNG plots in the current directory.

### Query the MCP Server
The MCP servers are integrated with Claude Code. Use these tools in conversation:
- `mcp__jenner-mcp__search(query="your search terms")` - For measles-specific info
- `mcp__jenner-core-mcp__search(query="your search terms")` - For general LASER info
- `mcp__jenner-mcp__generate_code(prompt="your code request")` - Generate measles code
- `mcp__jenner-core-mcp__generate_code(prompt="your code request")` - Generate general code

### Restart MCP Server
```bash
docker restart laser-mcp-test
docker ps | grep laser-mcp-test  # verify it's running
```

### Update Vector Store
Ingest runs in Docker — no local venv needed. If you add or update a PDF:
1. Run: `make ingest-measles` or `make ingest-core` (or `make ingest-all`)
2. Then restart the server: `make run-measles` (or `make run-core`)

The `run-*` targets rebuild the Docker images, picking up the updated vectorstore automatically.

## Measles Model Details

### Model Architecture
**Type**: Metapopulation SEIR (Susceptible-Exposed-Infectious-Recovered)

**Components** (modular design):
1. `MigrationComponent` - Gravity model migration between nodes
2. `TransmissionComponent` - S→E transitions based on force of infection
3. `ProgressionComponent` - E→I transitions after incubation
4. `RecoveryComponent` - I→R transitions after infectious period

### Parameters
```python
params = {
    "population_size": 500_000,
    "nodes": 10,
    "timesteps": 365,
    "initial_infected_fraction": 0.001,  # 0.1% in node 0
    "R0": 15,                            # Basic reproduction number
    "incubation_period": 10,             # days
    "infectious_period": 8,              # days
    "migration_constant": 0.0001         # Gravity model parameter
}
```

### Key Results
- **Epidemic duration**: ~90 days (complete burn-out)
- **Attack rate**: 100% (all agents infected)
- **Peak**: Day 30 with ~90,800 infectious
- **Spatial spread**: All 10 nodes infected within first few days
- **Migration effects**: Significant population redistribution observed

### Code Structure Lessons Learned

1. **LaserFrame Initialization**
   ```python
   # Create with capacity
   population = LaserFrame(capacity=total_pop)

   # Add properties
   population.add_scalar_property("node_id", dtype=np.int32)
   population.add_scalar_property("disease_state", dtype=np.int32)

   # LaserFrame may be pre-populated - don't call add() if already at capacity
   # Check error messages carefully
   ```

2. **Results Storage**
   ```python
   # Use simple numpy arrays instead of nested LaserFrame for results
   self.results_S = np.zeros((nodes, timesteps), dtype=np.int32)
   self.results_I = np.zeros((nodes, timesteps), dtype=np.int32)
   # etc.
   ```

3. **Component Pattern**
   ```python
   class MyComponent:
       def __init__(self, model):
           self.model = model
           self.population = model.population

       def step(self):
           # Modify population properties each timestep
           pass
   ```

## Common Issues & Solutions

### Issue: ModuleNotFoundError for langchain.text_splitter
**Solution**: Changed import to `from langchain_text_splitters import RecursiveCharacterTextSplitter`

### Issue: LaserFrame capacity exceeded
**Solution**: LaserFrame may pre-allocate agents. Don't call `add()` if already at capacity.

### Issue: Results storage index errors
**Solution**: Use plain numpy arrays instead of nested LaserFrame structures for time-series results.

### Issue: OpenAI API key not found in container
**Solution**:
1. Create `.env` file in project root with `OPENAI_API_KEY=...`
2. Run ingestion locally: `source venv/bin/activate && python ingest.py`
3. Copy vectorstore to container: `docker cp vectorstore laser-mcp-test:/app/`

## Next Steps & Ideas

### Potential Model Extensions
1. **Vaccination**: Add a vaccinated state and partial immunity
2. **Age structure**: Different transmission rates by age group
3. **Demographics**: Birth and death processes
4. **Seasonality**: Time-varying transmission (school terms, weather)
5. **Interventions**: Lockdowns, school closures, mask mandates
6. **Real geography**: Use actual population and distance data
7. **Calibration**: Fit to real outbreak data

### Potential MCP Improvements
1. Add more PDFs to the vector store
2. Improve code generation (currently just returns skeleton)
3. Add tool to retrieve specific code examples from documentation
4. Add tool to validate model code before running
5. Cache frequently accessed documentation sections

### Analysis Ideas
1. Parameter sensitivity analysis (vary R0, migration rate, etc.)
2. Compare metapopulation vs. single-node dynamics
3. Impact of intervention timing
4. Stochastic fadeout in smaller populations
5. Optimal vaccination strategies

## Important Commands Reference

```bash
# Activate environment
source venv/bin/activate

# Run model
python models/measles_metapop.py

# Check MCP server
docker ps | grep laser-mcp-test
docker logs laser-mcp-test --tail 50

# Restart MCP server
docker restart laser-mcp-test

# Update ingestion
python ingest.py
docker cp vectorstore laser-mcp-test:/app/
docker restart laser-mcp-test

# Git status
git status
git add .
git commit -m "Your message"
git push
```

## Dependencies

### Python Packages (in venv)
- laser-core (LASER framework)
- langchain-community
- langchain-text-splitters
- langchain-openai
- faiss-cpu
- python-dotenv
- numpy
- matplotlib
- pypdf

### External Services
- OpenAI API (for embeddings and search)
- Docker (for MCP server container)

## Notes for Future Sessions

1. **The measles model is fully functional** - it runs successfully and produces realistic results
2. **The MCP server has both PDFs indexed** - search works across all documentation
3. **The .env file contains the API key** - don't lose it
4. **Use the generate_code tool cautiously** - it only returns basic skeletons; better to write code yourself using search results
5. **The model demonstrates key metapopulation features** - migration, spatial spread, population redistribution
6. **All output files are in the project root** - CSV and PNG files are ready for analysis

## Questions to Consider

- Do we want to add more documentation PDFs to the vector store?
- Should we create additional model variants (vaccination, age structure)?
- Do we want to calibrate the model to real outbreak data?
- Should we create a model comparison framework?
- Do we need better visualization tools?

---

**Status**: ✅ Project is in good working state. MCP server operational, measles model functional, outputs generated and documented.
