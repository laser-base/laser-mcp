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

SERVER_NAME = "jenner-init-mcp"
SERVER_VERSION = os.environ.get("SERVER_VERSION", "unknown")
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "gpt-5-mini")
REVIEW_MODEL = os.environ.get("REVIEW_MODEL", "gpt-4o")
VECTORSTORE_DIR = "vectorstore_init"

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
# MCP
# -------------------------

mcp = FastMCP(
    name="jenner-init-mcp",
    instructions=(
        "RAG-powered laser-init assistant. laser-init bootstraps spatial "
        "epidemiological modeling with LASER by preparing geospatial, "
        "population, and demographic data via five geodata microservices "
        "(gadm, geoboundaries, unocha, unwpp, worldpop) plus a browser "
        "choropleth webapp. Use `search` to find laser-init documentation, "
        "microservice API details, and webapp usage. Use `generate_code` "
        "to write Python that calls laser-init's `laser-generate` CLI or "
        "the microservice HTTP APIs directly."
    )
)

# -------------------------
# Retrieval helper
# -------------------------

# Anchor queries that reliably retrieve foundational context regardless of
# the user's phrasing. Covers: microservice API surface, laser-generate CLI,
# laser_config.yaml, and the webapp UI.
_ANCHOR_QUERIES = [
    "gadm-service GET /boundaries/{ISO}/{level} GeoJSON FeatureCollection nodeid name gid",
    "worldpop-service POST /aggregate/{ISO} year GeoJSON stream population per polygon",
    "geoboundaries-service unocha-service unwpp-service API endpoints ISO country",
    "laser-generate CLI command entry point country iso admin level year",
    "laser_config.yaml service URLs configuration override localhost hardcoded",
    "browser webapp client.html Leaflet choropleth explorer copy laser-generate command",
    "laser-init installation uv sync Python 3.10 quickstart",
    "spatial scenario admin boundaries population raster aggregation workflow",
    "microservice docker build docker run port 8000 health check",
    "webservice-first workflow: gadm-service -> worldpop-service -> laser-generate",
]


def retrieve_context(query: str, k: int = 4) -> str:
    """Two-pass retrieval: anchor queries + user's semantic query, deduplicated."""
    seen = set()
    merged = []

    for anchor in _ANCHOR_QUERIES:
        for doc in db.similarity_search(anchor, k=3):
            if doc.page_content not in seen:
                seen.add(doc.page_content)
                merged.append(doc.page_content)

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
        "laser_init_docs_version": INGEST_METADATA.get("docs_version", "unknown"),
        "generation_model": GENERATION_MODEL,
        "review_model": REVIEW_MODEL,
        "vectorstore_dir": VECTORSTORE_DIR,
        "vectorstore_chunk_count": db.index.ntotal,
        "ingest_metadata": INGEST_METADATA,
    }


# -------------------------
# CODE GENERATION TOOL
# -------------------------

_SYSTEM_PROMPT = (
    "You are a laser-init assistant. laser-init bootstraps spatial LASER models "
    "by fetching administrative boundaries, population rasters, and demographic "
    "statistics through five geodata microservices, then generating a ready-to-run "
    "spatial scenario for laser-generic / laser-measles.\n"
    "\n"
    "IMPORTANT — laser-init API rules (these override anything in the context):\n"
    "\n"
    "1. WEBSERVICE-FIRST. Never download GADM shapefiles or WorldPop rasters "
    "   directly onto the user's machine. Instead, call the running microservices:\n"
    "     * gadm-service     : GET  /boundaries/{ISO}/{level}\n"
    "     * geoboundaries    : GET  /boundaries/{ISO}/{level}\n"
    "     * worldpop-service : POST /aggregate/{ISO}?year=YYYY   (body: GeoJSON FeatureCollection)\n"
    "     * unwpp-service    : GET  /pyramid/{ISO}?year=YYYY\n"
    "     * unocha-service   : GET  /crisis/{ISO}\n"
    "   The URLs come from `laser_config.yaml` (see the Configuration docs).\n"
    "\n"
    "2. `laser-generate` CLI. For end-to-end scenario building, use the\n"
    "   `laser-generate` command (installed by `uv sync` or `pip install .`).\n"
    "   Never re-implement the pipeline in raw Python if a CLI invocation covers it.\n"
    "\n"
    "3. `nodeid` is the stable integer key. Every FeatureCollection returned by\n"
    "   gadm-service / geoboundaries has a `nodeid` property (zero-based). WorldPop\n"
    "   aggregation returns `{nodeid: population}`. Preserve this mapping end-to-end.\n"
    "\n"
    "4. Streaming responses. `POST /aggregate` returns a streamed JSON body — use\n"
    "   an httpx or requests streaming pattern for large countries.\n"
    "\n"
    "5. Cache-friendliness. Do NOT redownload shapefiles or rasters yourself; the\n"
    "   microservices maintain shared local caches. If you need to pre-warm a country,\n"
    "   call `POST /prewarm/{ISO}` on the relevant service.\n"
    "\n"
    "6. Browser webapp. If the user wants an interactive preview, point them at\n"
    "   `services/gadm/client.html` (boundary explorer) or `services/worldpop/client.html`\n"
    "   (population choropleth). Both webapps read service URLs from\n"
    "   `laser_config.yaml` served next to the HTML file.\n"
    "\n"
    "Always generate a complete, runnable Python script. Do not ask clarifying "
    "questions — if the request is ambiguous, make reasonable assumptions and "
    "document them in comments."
)


@mcp.tool
def generate_code(prompt: str) -> dict:
    """
    Generate Python code that uses laser-init (CLI or microservice HTTP APIs)
    to prepare spatial modeling data.
    """

    context = retrieve_context(prompt)
    context_chunks = 0 if not context.strip() else context.count("\n\n") + 1

    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user",
             "content": f"Documentation context:\n\n{context}\n\nRequest:\n{prompt}"},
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
    Search laser-init documentation (docs/, microservice READMEs, webapp guide).
    """
    docs = db.similarity_search(query, k=5)
    return {"results": [doc.page_content for doc in docs]}


# -------------------------
# Server start
# -------------------------

if __name__ == "__main__":
    print(f"Starting {SERVER_NAME} on port 8000...")
    mcp.run(
        transport="http",
        port=8000,
        host="0.0.0.0"
    )
