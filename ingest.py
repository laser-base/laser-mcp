from dotenv import load_dotenv
load_dotenv()

import json
import os
import sys
from datetime import datetime, timezone
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS

def ingest(pdf_path="laser.pdf", persist_dir="vectorstore"):
    """
    Ingest a PDF document and create a FAISS vectorstore.

    Args:
        pdf_path: Path to the PDF file to ingest
        persist_dir: Directory where the vectorstore will be saved
    """
    print(f"Loading PDF: {pdf_path}")
    loader = PyPDFLoader(pdf_path)
    docs = loader.load()
    print(f"Loaded {len(docs)} pages")

    print("Splitting documents into chunks...")
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(docs)
    print(f"Created {len(chunks)} chunks")

    print("Creating embeddings and building vectorstore...")
    embedding_model = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")
    embeddings = OpenAIEmbeddings(model=embedding_model)
    vectordb = FAISS.from_documents(chunks, embeddings)

    print(f"Saving vectorstore to {persist_dir}/")
    vectordb.save_local(persist_dir)
    print(f"✓ Vector store successfully saved to {persist_dir}/")

    # Write metadata so the server can report provenance at runtime
    metadata = {
        "source_pdf": os.path.basename(pdf_path),
        "ingest_timestamp": datetime.now(timezone.utc).isoformat(),
        "page_count": len(docs),
        "chunk_count": len(chunks),
        "chunk_size": 800,
        "chunk_overlap": 100,
        "embedding_model": embedding_model,
    }
    metadata_path = os.path.join(persist_dir, "ingest_metadata.json")
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"✓ Ingest metadata written to {metadata_path}")

if __name__ == "__main__":
    # Parse command-line arguments
    if len(sys.argv) == 3:
        pdf_path = sys.argv[1]
        persist_dir = sys.argv[2]
        ingest(pdf_path, persist_dir)
    elif len(sys.argv) == 1:
        # No arguments, use defaults
        print("Using default values: laser.pdf -> vectorstore/")
        ingest()
    else:
        print("Usage: python ingest.py [pdf_path] [persist_dir]")
        print("Example: python ingest.py laser.pdf vectorstore")
        sys.exit(1)

