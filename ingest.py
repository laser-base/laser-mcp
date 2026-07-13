from dotenv import load_dotenv
load_dotenv()

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader, BSHTMLLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS


def ingest(source_path="laser.pdf", persist_dir="vectorstore"):
    """
    Ingest a PDF, HTML, or Markdown document and create a FAISS vectorstore.

    Args:
        source_path: Path to the source file (.pdf, .html/.htm, or .md/.markdown)
        persist_dir: Directory where the vectorstore will be saved
    """
    ext = source_path.lower().rsplit(".", 1)[-1]
    is_markdown = ext in ("md", "markdown")
    is_html = ext in ("html", "htm")

    if is_markdown:
        print(f"Loading Markdown: {source_path}")
        # Split on heading boundaries first to keep sections coherent. H4 is
        # included so the extra structure that concat_mkdocs's heading-demote
        # introduces (originally-H3 subsections in notebooks become H4 in the
        # combined doc) is picked up as a natural section boundary rather than
        # being handed to the fallback character splitter mid-code.
        header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#",    "h1"),
                ("##",   "h2"),
                ("###",  "h3"),
                ("####", "h4"),
            ],
            strip_headers=False,
        )
        raw = Path(source_path).read_text(encoding="utf-8")
        docs = header_splitter.split_text(raw)
        print(f"Loaded {len(docs)} sections")

        # Then split large sections that exceed chunk_size
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1200,
            chunk_overlap=150,
            separators=["\n```\n", "\n\n", "\n", " "],  # never split mid-fence
        )
        chunks = splitter.split_documents(docs)

    elif is_html:
        print(f"Loading HTML: {source_path}")
        loader = BSHTMLLoader(source_path, open_encoding="utf-8")
        docs = loader.load()
        print(f"Loaded {len(docs)} document(s)")
        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
        chunks = splitter.split_documents(docs)

    else:
        print(f"Loading PDF: {source_path}")
        loader = PyPDFLoader(source_path)
        docs = loader.load()
        print(f"Loaded {len(docs)} pages")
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

    metadata = {
        "source": os.path.basename(source_path),
        "format": "markdown" if is_markdown else ("html" if is_html else "pdf"),
        "ingest_timestamp": datetime.now(timezone.utc).isoformat(),
        "doc_count": len(docs),
        "chunk_count": len(chunks),
        "chunk_size": 1200 if is_markdown else 800,
        "chunk_overlap": 150 if is_markdown else 100,
        "embedding_model": embedding_model,
    }
    import re as _re
    # Explicit override via env, regardless of source format. Accept a package-
    # agnostic var plus the per-package names used historically.
    docs_version = (
        os.environ.get("LASER_DOCS_VERSION")
        or os.environ.get("LASER_MEASLES_DOCS_VERSION")
        or os.environ.get("LASER_GENERIC_DOCS_VERSION")
        or os.environ.get("LASER_CORE_DOCS_VERSION")
    )
    if not docs_version and is_markdown:
        # Extract from the header injected by the docs build, e.g.
        # "**laser-measles version: X.Y.Z**" or "**laser-generic version: X.Y.Z**"
        _m = _re.search(r"\*\*laser-[\w-]+ version:\s*([\w.\-]+)\*\*", raw)
        if _m:
            docs_version = _m.group(1)
    if not docs_version and not is_markdown and not is_html and docs:
        # Extract from PDF cover page: "Release X.Y.Z"
        _m = _re.search(r"Release\s+([\w.\-]+)", docs[0].page_content)
        if _m:
            docs_version = _m.group(1)
    if docs_version:
        metadata["docs_version"] = docs_version
    metadata_path = os.path.join(persist_dir, "ingest_metadata.json")
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"✓ Ingest metadata written to {metadata_path}")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        ingest(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 1:
        print("Using default values: laser.pdf -> vectorstore/")
        ingest()
    else:
        print("Usage: python ingest.py [source_path] [persist_dir]")
        print("Examples:")
        print("  python ingest.py laser-measles.pdf  vectorstore_measles")
        print("  python ingest.py combined.md        vectorstore_measles")
        sys.exit(1)
