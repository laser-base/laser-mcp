from dotenv import load_dotenv
load_dotenv()

import json
import logging
import os

logger = logging.getLogger(__name__)

from fastmcp import FastMCP

from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings

from openai import OpenAI

# -------------------------
# Server identity / traceability
# -------------------------

SERVER_NAME = "jenner-generic-mcp"
SERVER_VERSION = os.environ.get("SERVER_VERSION", "unknown")
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "gpt-5-mini")
REVIEW_MODEL = os.environ.get("REVIEW_MODEL", "gpt-4o")
VECTORSTORE_DIR = "vectorstore_generic"

# Load ingest metadata if present (written by ingest.py)
_metadata_path = os.path.join(VECTORSTORE_DIR, "ingest_metadata.json")
try:
    with open(_metadata_path) as _f:
        INGEST_METADATA = json.load(_f)
except (FileNotFoundError, json.JSONDecodeError) as exc:
    logger.warning(
        "Failed to load ingest metadata from '%s': %s. Falling back to empty metadata.",
        _metadata_path,
        exc,
    )
    INGEST_METADATA = {}

# -------------------------
# Initialize services
# -------------------------

client = OpenAI()

# Load embeddings and vectorstore ONCE
# Resolve model: ingest metadata > env var > hard default (must match ingest.py)
_default_embedding_model = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")
_embedding_model = INGEST_METADATA.get("embedding_model", _default_embedding_model)
try:
    embeddings = OpenAIEmbeddings(model=_embedding_model)
    db = FAISS.load_local(
        VECTORSTORE_DIR,
        embeddings,
        allow_dangerous_deserialization=True
    )
except Exception as e:
    raise RuntimeError(
        f"Failed to load FAISS vector store from '{VECTORSTORE_DIR}'. "
        "Ensure the directory exists, contains a valid index, and is readable. "
        f"Original error: {e}"
    )

# -------------------------
# MCP + FastAPI
# -------------------------

mcp = FastMCP(
    name="jenner-generic-mcp",
    instructions=(
        "RAG-powered LASER generic modeling assistant. "
        "Use `search` to find laser-generic modeling documentation. "
        "Use `generate_code` to create Python LASER generic models."
    )
)

# -------------------------
# Retrieval helper
# -------------------------

# Anchor queries that reliably retrieve foundational code chunks regardless of
# the user's phrasing. These cover Model assembly, disease components, vital
# dynamics, importation/seeding, and parameter/utility usage — always useful
# context for any laser-generic code generation request.
_ANCHOR_QUERIES = [
    "from laser.generic import Model model = Model(scenario, parameters) model.components model.run() hello world example",
    "from laser.generic.SIR import Susceptible Infectious Recovered Transmission SIR model components add_component",
    "from laser.generic.SI import Susceptible Infectious Transmission SI SIS model state",
    "from laser.generic.vitaldynamics import BirthsByCBR MortalityByCDR ConstantPopVitalDynamics births deaths crude birth rate; from laser.core.demographics import AliasedDistribution load_pyramid_csv; pyramid = AliasedDistribution(stable_age_dist); BirthsByCBR(model, birthrate_map, pyramid=pyramid)",
    "from laser.generic.importation import Infect_Random_Agents seed_infections_randomly seed initial infections importation",
    "from laser.generic.utils import PropertySet ValuesMap get_default_parameters parameters scenario patches population",
    "MigrationComponent2D get_gravity_migration_matrix gravity pops distances row normalize model.nodes.count step move agents between patches",
    "laser.generic spatial multi-patch gravity distance get_centroids migration network model.params PropertySet seed_infections_in_patch",
    "reading results model.nodes.S model.nodes.I model.nodes.E model.nodes.R arrays ticks nodes peak total final time series",
    "collecting results plotting laser.generic model output report node arrays save csv png",
    "from laser.generic.immunization import ImmunizationCampaign RoutineImmunization vaccination coverage age period",
    "from laser.generic.SIS import Susceptible Infectious Transmission SIS endemic; SIRS SEIRS waning immunity wandurdist Recovered return to susceptible",
    "from laser.core.distributions import exponential poisson constant_int gamma build infdurdist expdurdist wandurdist duration distribution callable",
    "attack rate final outbreak size SIR R0 fraction ever infected recovered; parameter sweep grid",
    "laser.generic scenario DataFrame patch id population lat lon parameters set_seed reproducible",
]


def retrieve_context(query: str, k: int = 4) -> str:
    """
    Retrieval in two parts:
    1. Anchor pass: fixed queries that always pull foundational code chunks
       (Model assembly, disease components, vital dynamics, seeding).
    2. Semantic pass: the user's actual query to capture request-specific context.
    Results are merged and deduplicated.
    """
    seen = set()
    merged = []

    # 1) Anchor pass — k=3 each so we get the top chunk per anchor
    for anchor in _ANCHOR_QUERIES:
        for doc in db.similarity_search(anchor, k=3):
            if doc.page_content not in seen:
                seen.add(doc.page_content)
                merged.append(doc.page_content)

    # 2) Semantic pass — user's query for request-specific context
    for doc in db.similarity_search(query, k=k):
        if doc.page_content not in seen:
            seen.add(doc.page_content)
            merged.append(doc.page_content)

    return "\n\n".join(merged)


# -------------------------
# VERSION / TRACEABILITY TOOL
# -------------------------

@mcp.tool
def version_info() -> dict:
    """
    Return version and provenance information about this MCP server instance.
    Use this to identify which server you are talking to, which models it uses,
    and what documentation was indexed into its vectorstore.
    """
    return {
        "server_name": SERVER_NAME,
        "server_version": SERVER_VERSION,
        "laser_generic_docs_version": INGEST_METADATA.get("docs_version", "unknown"),
        "generation_model": GENERATION_MODEL,
        "review_model": REVIEW_MODEL,
        "vectorstore_dir": VECTORSTORE_DIR,
        "vectorstore_chunk_count": db.index.ntotal,
        "ingest_metadata": INGEST_METADATA,
    }


# -------------------------
# CODE GENERATION TOOL
# -------------------------

@mcp.tool
def generate_code(prompt: str) -> dict:
    """
    Generate Python model code using laser-generic documentation.
    """

    context = retrieve_context(prompt)
    context_chunks = 0 if not context.strip() else context.count("\n\n") + 1

    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a LASER generic modeling assistant. "
                    "Use the documentation context provided to write clean, complete, runnable Python scripts "
                    "using the laser-generic library. "
                    "Follow the patterns shown in the documentation examples and tutorials. "
                    "Always generate a complete, runnable Python script — never ask clarifying questions. "
                    "If the request is ambiguous, make reasonable assumptions and document them in comments.\n\n"
                    "IMPORTANT — laser-generic import and API rules (these override anything in the context):\n"
                    "1. Always import from the `laser.generic` namespace using dot notation. "
                    "NEVER use `laser_generic` with an underscore, and NEVER import `laser.measles` — "
                    "that package is not installed and does not exist in this environment.\n"
                    "2. The model class is `from laser.generic import Model` (or `from laser.generic.model import Model`).\n"
                    "3. Disease components live in per-model modules — import them from the module "
                    "matching the model you are building: "
                    "`from laser.generic.SIR import Susceptible, Infectious, Recovered, Transmission` "
                    "(likewise SI, SIS, SEIR, SIRS, SEIRS — SEIR/SEIRS also expose `Exposed`). "
                    "Prefer these per-module classes; do NOT reach into `laser.generic.components` for the "
                    "low-level variants (`TransmissionSI`, `TransmissionSE`, `InfectiousIR`, …) — their "
                    "names are misleading (e.g. `components.TransmissionSI` still REQUIRES an `infdurdist` "
                    "argument).\n"
                    "3a. Component constructor signatures differ by disease model — match them EXACTLY. "
                    "Build duration distributions as callables from laser.core.distributions "
                    "(e.g. `from laser.core.distributions import exponential, poisson, constant_int`) "
                    "and pass them positionally:\n"
                    "    - SI:    Infectious(model); Transmission(model)                                         [permanent infection — no duration]\n"
                    "    - SIS:   Infectious(model, infdurdist); Transmission(model, infdurdist)\n"
                    "    - SIR:   Infectious(model, infdurdist); Recovered(model); Transmission(model, infdurdist)\n"
                    "    - SIRS:  Infectious(model, infdurdist, wandurdist); Recovered(model, wandurdist); Transmission(model, infdurdist)   [wandurdist = waning-immunity duration]\n"
                    "    - SEIR:  Exposed(model, expdurdist, infdurdist); Infectious(model, infdurdist); Recovered(model); Transmission(model, expdurdist)\n"
                    "    - SEIRS: Exposed(model, expdurdist, infdurdist); Infectious(model, infdurdist, wandurdist); Recovered(model, wandurdist); Transmission(model, expdurdist)\n"
                    "    KEY: the Transmission component takes expdurdist for SE* models but infdurdist for "
                    "the rest; *RS models add a waning distribution wandurdist; Susceptible(model) takes only model.\n"
                    "4. Vital dynamics: `from laser.generic.vitaldynamics import "
                    "BirthsByCBR, MortalityByCDR, MortalityByEstimator, ConstantPopVitalDynamics`. "
                    "`MortalityByCDR(model, mortalityrates)` (deaths) and "
                    "`ConstantPopVitalDynamics(model, recycle_rates)` (balanced births+deaths, population "
                    "conserved) need NO age pyramid. `BirthsByCBR(model, birthrates, pyramid=...)` REQUIRES "
                    "a `pyramid` argument that is an `AliasedDistribution` (NOT a raw array), and "
                    "`AliasedDistribution` / `load_pyramid_csv` are imported from `laser.core.demographics` "
                    "(NOT `laser.core.distributions`). A simple synthetic pyramid works — e.g. "
                    "`from laser.core.demographics import AliasedDistribution; "
                    "pyramid = AliasedDistribution(np.array(1000 * np.exp(-0.02 * np.arange(89))))` — then "
                    "`BirthsByCBR(model, birthrate_map, pyramid=pyramid)`. Never pass a degenerate/empty "
                    "array as the pyramid (it causes `ValueError: high <= 0`).\n"
                    "5. Seeding / importation: `seed_infections_randomly(model, n)` (from "
                    "laser.generic.importation) infects n random susceptibles — it sets agent `state` and "
                    "draws the infection timer from `model.params.inf_mean` (so `inf_mean` MUST be in params). "
                    "Use it ONLY for INITIAL seeding, called BEFORE `model.run()`. For periodic / mid-run "
                    "importation it is NOT sufficient — it does not update the node-level counts, so "
                    "Transmission won't pick the imports up and the outbreak never starts (peak stays 0). "
                    "Instead write a custom component whose `step(self, tick)` (a) picks random SUSCEPTIBLE "
                    "agents, (b) sets their `state` to INFECTIOUS and their `itimer` from the infectious-"
                    "duration distribution, AND (c) updates the node counts for the next tick: "
                    "`self.model.nodes.S[tick + 1] -= n_by_node; self.model.nodes.I[tick + 1] += n_by_node` "
                    "(this is the documentation's Importation pattern). `Infect_Random_Agents` is NOT a "
                    "per-tick component (no `step` method). There is NO `Importation` class to import.\n"
                    "6. Immunization: `from laser.generic.immunization import ImmunizationCampaign, RoutineImmunization`.\n"
                    "7. Parameters / utilities: `from laser.generic.utils import "
                    "PropertySet, ValuesMap, get_default_parameters, get_centroids`. "
                    "Spatial helpers (`gravity`, `distance`, `set_seed`) come from `laser.generic.model`.\n"
                    "8. Reading results: there is NO `StateTracker` or `ResultsWriter` in laser.generic. "
                    "Compartment time series are tracked at the NODE level as arrays on `model.nodes`: "
                    "`model.nodes.S`, `model.nodes.I`, `model.nodes.E`, `model.nodes.R` (and "
                    "`newly_infectious` / `newly_infected` where relevant), each shaped "
                    "`[n_ticks, n_nodes]`. For a single-patch model use column 0 (e.g. "
                    "`model.nodes.I[:, 0]`); for totals across patches sum over axis=1; peak = `.max()`, "
                    "final = last tick. Do NOT compute compartment counts by testing the per-agent "
                    "`model.people.state` against a literal integer (e.g. `people.state == 1`) — prefer the "
                    "node-level arrays above. If you genuinely need per-agent state, compare against the "
                    "State enum value (e.g. `SIR.State.INFECTIOUS.value`), never a bare literal. When "
                    "RECORDING a series from INSIDE a custom component's `step(self, tick)`, the node array "
                    "for the CURRENT tick may not be written yet (disease components write it during their "
                    "own step), so reading `model.nodes.I[tick, 0]` there can yield 0 — instead count agents "
                    "directly, e.g. `int((self.model.people.state == SIR.State.INFECTIOUS.value).sum())`. "
                    "Reading `model.nodes.I[:, 0]` AFTER `model.run()` is always safe.\n"
                    "9. LaserFrame properties: modify in place (e.g. `frame.S[:] = new_values`); never "
                    "reassign a property (raises RuntimeError 'Cannot reassign property'). Use attribute "
                    "access (`frame.state`), never subscripts (`frame['state']`).\n"
                    "10. `model.params` is a `PropertySet`, NOT a dict: read parameters by attribute "
                    "(`model.params.seed`) or `getattr(model.params, 'name', default)` for optional ones. "
                    "It has NO `.get()` method.\n"
                    "11. Custom components are plain classes the model calls as `component.step(tick)` each "
                    "tick. Store the model in `__init__` as `self.model = model` and reference "
                    "`self.model.people` / `self.model.nodes` inside `step(self, tick)` — never a bare "
                    "module-level `model`. `model.nodes` is a LaserFrame; the number of patches is "
                    "`model.nodes.count` (an int) — do not treat `model.nodes` itself as an int.\n"
                    "12. Spatial / multi-patch models with migration: follow the documentation's "
                    "`MigrationComponent2D` example. Build the migration matrix with "
                    "`from laser.generic.model import gravity` — signature "
                    "`gravity(pops, distances, k, a, b, c)` takes ONE 1-D population array and a 2-D "
                    "distance matrix (do NOT pass two population arrays); then row-normalize "
                    "`m /= m.sum(axis=1, keepdims=True)`. Build the NxN inter-patch distance matrix by "
                    "calling `distance(lats, lons)` (from laser.generic.model) where `lats`/`lons` are 1-D "
                    "arrays of patch latitudes/longitudes — passing just those two vectors returns the full "
                    "NxN great-circle distance matrix (do NOT pass a single 2-D coordinate array, and do NOT "
                    "call `distance(centroids)`). Define `lats`/`lons` as plain 1-D numpy arrays of the patch "
                    "coordinates you choose (or read existing scenario columns with "
                    "`scenario['lat'].to_numpy()` / `scenario['lon'].to_numpy()`). NEVER call "
                    "`get_centroids(scenario)` and never unpack it as `lats, lons` — `get_centroids` takes a "
                    "geopandas GeoDataFrame of polygons and returns an Nx2 array, NOT a `(lats, lons)` tuple, "
                    "and a normal scenario DataFrame will raise `ValueError: too many values to unpack` / "
                    "`y attribute access only provided for Point geometries`. Seed initial "
                    "infections with `seed_infections_in_patch(model, ipatch, n)` or "
                    "`seed_infections_randomly(model, n)` (both set the infection timer from "
                    "`model.params.inf_mean`); do not add `Infect_Random_Agents` to components (no `step`).\n"
                    "13. Required parameters: the model's `PropertySet` MUST include `beta` (the per-day "
                    "transmission rate) — the Transmission component reads `model.params.beta` and raises "
                    "AttributeError without it — plus `nticks` (number of ticks to run) and `seed`. Build it "
                    "like `params = PropertySet({\"nticks\": N, \"seed\": S, \"beta\": B})` (or "
                    "`get_default_parameters() | {\"nticks\": N, \"beta\": B}`). Also include "
                    "`inf_mean` (mean infectious duration in days) whenever you call "
                    "`seed_infections_randomly` / `seed_infections_in_patch`, since they read it to set the "
                    "infection timer.\n"
                    "IMPORTANT: Check your code against the Common Gotchas section in the documentation "
                    "if it is present in the context. Pay special attention to correct import paths, "
                    "API signatures, and data types."
                ),
            },
            {
                "role": "user",
                "content": f"Documentation context:\n\n{context}\n\nRequest:\n{prompt}",
            },
        ],
    )

    code = response.choices[0].message.content.strip()

    return {
        "code": code,
        "server_name": SERVER_NAME,
        "server_version": SERVER_VERSION,
        "generation_model": GENERATION_MODEL,
        "context_chunks_retrieved": context_chunks,
    }


# -------------------------
# SEARCH TOOL
# -------------------------

@mcp.tool
def search(query: str) -> dict:
    """
    Search laser-generic LASER documentation.
    """

    docs = db.similarity_search(query, k=5)

    return {
        "results": [doc.page_content for doc in docs]
    }


# -------------------------
# Server start
# -------------------------

if __name__ == "__main__":
    print("Starting jenner-generic-mcp on port 8000...")
    mcp.run(
        transport="http",
        port=8000,
        host="0.0.0.0"
    )
