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
    name="jenner-measles-mcp",
    instructions="RAG-powered LASER measles modeling assistant. Use `search` to find measles-specific modeling info, and `generate_code` to write measles model code using laser_core."
)

@mcp.tool
def generate_code(prompt: str) -> dict:
    """Generate Python measles model code based on retrieved context from laser-measles documentation."""
    db = FAISS.load_local("vectorstore_measles", OpenAIEmbeddings(), allow_dangerous_deserialization=True)
    docs = db.similarity_search(prompt, k=5)
    context = "\n\n".join(doc.page_content for doc in docs)

    openai.api_key = os.getenv("OPENAI_API_KEY")
    client = openai.OpenAI()

    completion = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are a LASER measles modeling assistant. Use the context below to write clean, modular Python code using the laser_core library. Use LASER design patterns including LaserFrames, Components, and PropertySets. Focus on measles-specific features like SEIR compartments, age structure, vaccination, and maternal immunity where appropriate."},
            {"role": "user", "content": f"Context:\n{context}\n\nPrompt: {prompt}"}
        ]
    )

    return {"code": completion.choices[0].message.content}

@mcp.tool
def search(query: str) -> dict:
    """Search measles-specific LASER documentation for a given query."""
    db = FAISS.load_local("vectorstore_measles", OpenAIEmbeddings(), allow_dangerous_deserialization=True)
    docs = db.similarity_search(query, k=5)
    return {"results": [doc.page_content for doc in docs]}

if __name__ == "__main__":
    port = 8000 # int(os.getenv("PORT_MEASLES", "9766"))
    print(f"Starting jenner-measles-mcp on port {port}...")
    mcp.run(transport="http", port=8000, host="0.0.0.0")
