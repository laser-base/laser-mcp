from dotenv import load_dotenv
load_dotenv()

from fastmcp import FastMCP
from fastapi import FastAPI
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OpenAIEmbeddings
import openai
import os
import textwrap

# Create FastAPI app and MCP server from it
app = FastAPI()
mcp = FastMCP.from_fastapi(
    app=app,
    name="jenner-measles-mcp",
    instructions="RAG-powered LASER measles modeling assistant. Use `search` to find measles-specific modeling info, and `generate_code` to write measles model code using laser-measles."
)

@mcp.tool
def generate_code(prompt: str) -> dict:
    """Generate Python measles model code based on retrieved context from laser-measles documentation."""
    db = FAISS.load_local("vectorstore_measles", OpenAIEmbeddings(), allow_dangerous_deserialization=True)
    docs = db.similarity_search(prompt, k=8)
    context = "\n\n".join(doc.page_content for doc in docs)

    openai.api_key = os.getenv("OPENAI_API_KEY")
    client = openai.OpenAI()

    system_prompt = textwrap.dedent("""
    You are a laser-measles modeling assistant. Use the documentation context below to write clean, correct, working Python code. All imports, class names, method signatures, and usage patterns must come from the documentation context provided — do not invent or assume API details that are not shown there. Use laser-measles architecture, API, design patterns, classes and functions wherever possible.
    """).strip()

    completion = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Documentation context:\n{context}\n\nCode generation request: {prompt}"}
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
    print("Starting jenner-measles-mcp on port 8000...")
    mcp.run(transport="http", port=8000, host="0.0.0.0")
