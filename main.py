from dotenv import load_dotenv
load_dotenv()

from fastmcp import FastMCP
from fastapi import FastAPI
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OpenAIEmbeddings
from starlette.middleware import Middleware
import json
import logging
import openai
import os

logger = logging.getLogger(__name__)

SERVER_VERSION = os.environ.get("SERVER_VERSION", "unknown")
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "gpt-4o")

_metadata_path = os.path.join("vectorstore", "ingest_metadata.json")
try:
    with open(_metadata_path) as _f:
        INGEST_METADATA = json.load(_f)
except (OSError, json.JSONDecodeError) as exc:
    logger.warning(
        "Failed to load ingest metadata from '%s': %s. Falling back to empty metadata.",
        _metadata_path,
        exc,
    )
    INGEST_METADATA = {}

db = FAISS.load_local("vectorstore", OpenAIEmbeddings(), allow_dangerous_deserialization=True)

# Create FastAPI app and MCP server from it
app = FastAPI()
mcp = FastMCP.from_fastapi(
    app=app,
    name="jenner-mcp",
    instructions="RAG-powered LASER modeling assistant. Use `search` to find info, and `generate_code` to write model code."
)

@mcp.tool
def version_info() -> dict:
    """Return server identity: version, generation model, and vectorstore size."""
    return {
        "server_version": SERVER_VERSION,
        "generation_model": GENERATION_MODEL,
        "laser_core_docs_version": INGEST_METADATA.get("docs_version", "unknown"),
        "vectorstore_name": "vectorstore",
        "vectorstore_chunk_count": db.index.ntotal,
    }

@mcp.tool
def generate_code(prompt: str) -> dict:
    """Generate Python code based on retrieved context."""
    docs = db.similarity_search(prompt, k=5)
    context = "\n\n".join(doc.page_content for doc in docs)

    client = openai.OpenAI()

    completion = client.chat.completions.create(
        model=GENERATION_MODEL,
        messages=[
            {"role": "system", "content": (
                "You are a LASER modeling assistant. Use the context below to write clean, modular Python code using the laser-core library. "
                "Use LASER design patterns wherever possible including LaserFrames, Components, and PropertySets. Exploit sample code wherever possible.\n\n"
                "IMPORTANT — laser-core 1.0 API (these rules override anything in the context):\n"
                "1. Imports: always use the namespace package:\n"
                "     from laser.core import LaserFrame, PropertySet, SortedQueue\n"
                "   Never use 'import laser_core' or 'from laser_core import ...' — that is the old (<1.0) API.\n"
                "2. LaserFrame construction: LaserFrame(capacity=N) pre-fills count=N immediately — do NOT call .add() afterwards.\n"
                "     frame = LaserFrame(capacity=1000)\n"
                "3. Adding properties: use add_scalar_property(name, dtype=..., default=0) or add_vector_property / add_array_property.\n"
                "   There is NO add_property() method.\n"
                "4. Property access: always use attribute access, never subscript:\n"
                "     frame.state          # correct\n"
                "     frame['state']       # WRONG — raises TypeError\n"
                "5. squash(mask) takes a boolean numpy array where True = keep, False = remove.\n"
            )},
            {"role": "user", "content": f"Context:\n{context}\n\nPrompt: {prompt}"}
        ]
    )

    return {"code": completion.choices[0].message.content}

@mcp.tool
def search(query: str) -> dict:
    """Search relevant documents for a given query."""
    docs = db.similarity_search(query, k=5)
    return {"results": [doc.page_content for doc in docs]}

# MethodNotFoundMiddleware: shared with main_measles.py — see that file for docs.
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
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return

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
                req_id = data["id"]
                error_body = json.dumps({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method!r}"},
                }).encode()
                await send({"type": "http.response.start", "status": 200,
                            "headers": [[b"content-type", b"application/json"],
                                        [b"content-length", str(len(error_body)).encode()]]})
                await send({"type": "http.response.body", "body": error_body, "more_body": False})
                return
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass

        replayed = False

        async def replay_receive():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


if __name__ == "__main__":
    print("Starting jenner-mcp on port 8000...")
    mcp.run(transport="http", port=8000, host="0.0.0.0",
            middleware=[Middleware(MethodNotFoundMiddleware)])
