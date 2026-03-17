from dotenv import load_dotenv
load_dotenv()

import json
import os
import textwrap
import logging

from fastmcp import FastMCP
from fastapi import FastAPI

from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OpenAIEmbeddings

from openai import OpenAI

logger = logging.getLogger(__name__)

# -------------------------
# Server identity / traceability
# -------------------------

SERVER_NAME = "jenner-measles-mcp"
SERVER_VERSION = os.environ.get("SERVER_VERSION", "unknown")
GENERATION_MODEL = os.environ.get("GENERATION_MODEL", "gpt-5")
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
try:
    embeddings = OpenAIEmbeddings()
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

app = FastAPI()

mcp = FastMCP.from_fastapi(
    app=app,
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
    context_chunks = context.count("\n\n") + 1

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
                    "Follow the patterns shown in the documentation examples and tutorials."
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


def generate_code_strict(prompt: str) -> dict:
    """
    Parked: two-pass strict-rules version of generate_code.
    Kept for reference — produces over-cautious refusal-style output when retrieval is incomplete.
    """

    context = retrieve_context(prompt)
    context_chunks = context.count("\n\n") + 1

    system_prompt = textwrap.dedent("""
    You are an expert LASER measles modeling assistant.


    Your job is to write correct Python code using the laser-measles
    modeling framework.

    STRICT RULES:

    1. Only use APIs, classes, and functions appearing in the documentation context.
    2. Do not invent methods or parameters.
    3. Prefer complete working scripts.
    4. Follow typical LASER modeling structure.
    5. Include necessary imports.
    6. If documentation is insufficient, explain what is missing.
    7. CRITICAL: The package is ALWAYS imported as `laser.measles` (dot notation).
       NEVER write `laser_measles` (underscore). There is no such package.

    INTERNAL WORKFLOW:

    Step 1: Reason about the modeling approach.
    Step 2: Determine the correct classes and APIs.
    Step 3: Write the final Python script.

    Only output the final Python code.
    """)

    user_prompt = f"""
Documentation context:

{context}

User request:
{prompt}
"""

    response = client.chat.completions.create(
        model=GENERATION_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    code = response.choices[0].message.content.strip()

    review_prompt = f"""
Check the following Python code.

Verify that:
- All APIs exist in the documentation context.
- No hallucinated classes or parameters appear.
- Imports are correct.
- CRITICAL: The package is ALWAYS imported as `laser.measles` (dot notation).
If `laser_measles` (underscore) appears anywhere, replace it with `laser.measles`.

If problems exist, fix them.

Return ONLY corrected Python code.

Documentation context:
{context}

Code:
{code}
"""

    review = client.chat.completions.create(
        model=REVIEW_MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": "You are a strict code reviewer."},
            {"role": "user", "content": review_prompt},
        ],
    )

    final_code = review.choices[0].message.content.strip()

    return {
        "code": final_code,
        "server_name": SERVER_NAME,
        "server_version": SERVER_VERSION,
        "generation_model": GENERATION_MODEL,
        "review_model": REVIEW_MODEL,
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
# Server start
# -------------------------

if __name__ == "__main__":
    print("Starting jenner-measles-mcp on port 8000...")
    mcp.run(
        transport="http",
        port=8000,
        host="0.0.0.0"
    )
