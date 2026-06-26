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
    "common gotchas import namespace disease components infdurdist wandurdist expdurdist PropertySet beta nticks inf_mean LaserFrame node-level results custom component step migration distance gravity",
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
                    "IMPORTANT — deployment note: always import from the `laser.generic` namespace "
                    "using dot notation (never `laser_generic` with an underscore). "
                    "NEVER import `laser.measles` — that package is not installed here.\n\n"
                    "IMPORTANT: The documentation context includes a 'Common gotchas' page. "
                    "Consult it for correct import paths, component constructor signatures, "
                    "required parameters, and other API details before writing any code."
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
