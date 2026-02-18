from dotenv import load_dotenv
load_dotenv()

from fastmcp import FastMCP
from fastapi import FastAPI
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OpenAIEmbeddings
import openai
import os

# Create FastAPI app and MCP server from it
app = FastAPI()
mcp = FastMCP.from_fastapi(
    app=app,
    name="jenner-mcp",
    instructions="RAG-powered LASER modeling assistant. Use `search` to find info, and `generate_code` to write model code."
)

@mcp.tool
def generate_code(prompt: str) -> dict:
    """Generate Python code based on retrieved context."""
    db = FAISS.load_local("vectorstore", OpenAIEmbeddings(), allow_dangerous_deserialization=True)
    docs = db.similarity_search(prompt, k=5)
    context = "\n\n".join(doc.page_content for doc in docs)

    openai.api_key = os.getenv("OPENAI_API_KEY")
    client = openai.OpenAI()

    completion = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are a LASER modeling assistant. Use the context below to write clean, modular Python code using the laser-core library. Use LASER design patterns wherever possible including LaserFrames, Components, and PropertySets. Exploit sample code wherever possible."},
            {"role": "user", "content": f"Context:\n{context}\n\nPrompt: {prompt}"}
        ]
    )

    return {"code": completion.choices[0].message.content}

@mcp.tool
def search(query: str) -> dict:
    """Search relevant documents for a given query."""
    db = FAISS.load_local("vectorstore", OpenAIEmbeddings(), allow_dangerous_deserialization=True)
    docs = db.similarity_search(query, k=5)
    return {"results": [doc.page_content for doc in docs]}

if __name__ == "__main__":
    port = 8000 # int(os.getenv("PORT_CORE", "9765"))
    print(f"Starting jenner-mcp on port {port}...")
    mcp.run(transport="http", port=8000, host="0.0.0.0")
