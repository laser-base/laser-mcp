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
    "from laser.generic.vitaldynamics import BirthsByCBR MortalityByCDR MortalityByEstimator ConstantPopVitalDynamics births deaths",
    "from laser.generic.importation import Infect_Random_Agents seed_infections_randomly seed initial infections importation",
    "from laser.generic.utils import PropertySet ValuesMap get_default_parameters parameters scenario patches population",
    "MigrationComponent2D get_gravity_migration_matrix gravity pops distances row normalize model.nodes.count step move agents between patches",
    "laser.generic spatial multi-patch gravity distance get_centroids migration network model.params PropertySet seed_infections_in_patch",
    "reading results model.nodes.S model.nodes.I model.nodes.E model.nodes.R arrays ticks nodes peak total final time series",
    "collecting results plotting laser.generic model output report node arrays save csv png",
    "from laser.generic.immunization import ImmunizationCampaign RoutineImmunization vaccination coverage",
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
                    "3a. Component constructor arguments differ by model — match them exactly:\n"
                    "    - SIR/SEIR/SIRS/SEIRS: `Infectious(model, infdurdist)` and "
                    "`Transmission(model, infdurdist)` REQUIRE an infectious-duration distribution "
                    "`infdurdist` (a callable, e.g. from a laser distribution helper) as the first "
                    "positional argument after `model`. Build that distribution and pass it to BOTH.\n"
                    "    - SI/SIS: `SI.Infectious(model)` and `SI.Transmission(model)` take NO duration "
                    "argument (SI has no recovery). Do not pass `infdurdist` to SI components.\n"
                    "    - `Susceptible(model)` and `Recovered(model)` take only `model`.\n"
                    "4. Vital dynamics: `from laser.generic.vitaldynamics import "
                    "BirthsByCBR, MortalityByCDR, MortalityByEstimator, ConstantPopVitalDynamics`.\n"
                    "5. Seeding / importation: `from laser.generic.importation import "
                    "Infect_Random_Agents, Infect_Agents_In_Patch, seed_infections_randomly`. "
                    "There is NO class named `Importation`.\n"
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
                    "State enum value (e.g. `SIR.State.INFECTIOUS.value`), never a bare literal.\n"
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
                    "`m /= m.sum(axis=1, keepdims=True)`. Build the distance matrix from node coordinates "
                    "via `from laser.generic.model import distance, get_centroids`. Seed initial "
                    "infections with `from laser.generic.utils import seed_infections_in_patch` (or "
                    "`seed_infections_randomly`), or add `Infect_Random_Agents(model)` to the components.\n"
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
