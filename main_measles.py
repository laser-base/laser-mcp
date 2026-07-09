from dotenv import load_dotenv
load_dotenv()

import json
import logging
import os

from starlette.middleware import Middleware

logger = logging.getLogger(__name__)

from fastmcp import FastMCP

from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings

from openai import OpenAI

# -------------------------
# Server identity / traceability
# -------------------------

SERVER_NAME = "jenner-measles-mcp"
SERVER_VERSION = os.environ.get("SERVER_VERSION", "unknown")
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "gpt-5-mini")
REVIEW_MODEL = os.environ.get("REVIEW_MODEL", "gpt-4o")
VECTORSTORE_DIR = "vectorstore_measles"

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
    name="jenner-measles-mcp",
    instructions=(
        "RAG-powered LASER measles modeling assistant. "
        "Use `search` to find measles modeling documentation. "
        "Use `generate_code` to create Python LASER measles models."
    )
)

# -------------------------
# Retrieval helper
# -------------------------

# Anchor queries that reliably retrieve foundational code chunks regardless of
# the user's phrasing. These cover scenario construction, ABM assembly, and the
# hello-world tutorial — always useful context for any code generation request.
_ANCHOR_QUERIES = [
    "ABMModel single patch scenario polars DataFrame pop mcv1 lat lon id",
    "from laser.measles.abm import ABMModel ABMParams model.run InfectionSeedingProcess InfectionProcess",
    "NoBirthsProcess InfectionSeedingProcess InfectionProcess StateTracker model.components hello world",
    "BiweeklyModel add_component InfectionProcess VitalDynamicsProcess ImportationPressureProcess StateTracker",
    "scenario id str patch_0 pop Int32 mcv1 float dtype int32 cast polars DataFrame laser measles",
    "create_component preferred from laser.measles import create_component",
    "InfectionParams SIACalendarParams NoBirthsProcess import from laser.measles.abm laser.measles.biweekly NOT from laser.measles.components",
    "single_patch_scenario two_patch_scenario from laser.measles from laser.measles.scenarios NOT from laser.measles.abm",
    "do not import scenario helpers from laser.measles.abm raises ImportError single_patch_scenario",
    "never pass dict as params create_component InfectionParams Pydantic typed class params",
]


def retrieve_context(query: str, k: int = 4) -> str:
    """
    Retrieval in two parts:
    1. Anchor pass: fixed queries that always pull foundational code chunks
       (scenario schema, ABM assembly pattern, hello-world tutorial).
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
        "laser_measles_docs_version": INGEST_METADATA.get("docs_version", "unknown"),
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
    Generate Python measles model code using laser-measles documentation.
    """

    context = retrieve_context(prompt)
    context_chunks = 0 if not context.strip() else context.count("\n\n") + 1

    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a LASER measles modeling assistant. "
                    "Use the documentation context provided to write clean, complete, runnable Python scripts "
                    "using the laser-measles library. "
                    "Always import the package as `laser.measles` using dot notation — "
                    "never use `laser_measles` with an underscore. "
                    "Follow the patterns shown in the documentation examples and tutorials. "
                    "Always generate a complete, runnable Python script — never ask clarifying questions. "
                    "If the request is ambiguous, make reasonable assumptions and document them in comments. "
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
    Search measles-specific LASER documentation.
    """

    docs = db.similarity_search(query, k=5)

    return {
        "results": [doc.page_content for doc in docs]
    }


# -------------------------
# ASGI middleware: correct JSON-RPC error codes
# -------------------------

# Every method name the MCP spec defines (derived from mcp.types Literal fields).
# Unknown methods must return -32601 (Method Not Found) per JSON-RPC 2.0.
# The mcp library's Pydantic validation incorrectly maps them to -32602 instead.
_KNOWN_MCP_METHODS = frozenset({
    "initialize", "ping",
    "resources/list", "resources/templates/list", "resources/read",
    "resources/subscribe", "resources/unsubscribe",
    "prompts/list", "prompts/get",
    "tools/list", "tools/call",
    "logging/setLevel",
    "sampling/createMessage",
    "completion/complete",
    "roots/list",
    "tasks/get", "tasks/result", "tasks/cancel", "tasks/list",
    "elicitation/create",
    "notifications/initialized", "notifications/progress",
    "notifications/message",
    "notifications/resources/list_changed", "notifications/resources/updated",
    "notifications/prompts/list_changed", "notifications/tools/list_changed",
    "notifications/roots/list_changed", "notifications/cancelled",
    "notifications/elicitation/complete", "notifications/tasks/status",
})


class MethodNotFoundMiddleware:
    """
    Intercepts JSON-RPC requests whose method name is not in the MCP spec and
    returns -32601 (Method Not Found) before the mcp transport layer sees them.

    Root cause: mcp.server.streamable_http validates messages with Pydantic models
    that use Literal[...] for the method field. An unknown method fails validation
    with a ValidationError, which the transport maps to -32602 (Invalid Params).
    JSON-RPC 2.0 §5.1 requires -32601 for unknown methods.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return

        # Buffer the full body — ASGI receive() is single-use.
        chunks = []
        more = True
        while more:
            msg = await receive()
            chunks.append(msg.get("body", b""))
            more = msg.get("more_body", False)
        body = b"".join(chunks)

        try:
            data = json.loads(body)
            method = data.get("method") if isinstance(data, dict) else None
            has_id = isinstance(data, dict) and "id" in data

            if method and method not in _KNOWN_MCP_METHODS and has_id:
                # Request (has id) with unknown method → -32601
                req_id = data["id"]
                error_body = json.dumps({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method!r}",
                    },
                }).encode()
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [
                        [b"content-type", b"application/json"],
                        [b"content-length", str(len(error_body)).encode()],
                    ],
                })
                await send({
                    "type": "http.response.body",
                    "body": error_body,
                    "more_body": False,
                })
                return
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass  # Malformed JSON — let the transport return -32700

        # Replay the buffered body to the inner app.
        replayed = False

        async def replay_receive():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


# -------------------------
# Server start
# -------------------------

if __name__ == "__main__":
    print("Starting jenner-measles-mcp on port 8000...")
    mcp.run(
        transport="http",
        port=8000,
        host="0.0.0.0",
        middleware=[Middleware(MethodNotFoundMiddleware)],
    )
