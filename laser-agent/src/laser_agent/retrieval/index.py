"""FAISS index loading + ingest-metadata access.

Thin adapter over the existing ``vectorstore_generic/`` index (built by the repo-root
``ingest.py``). Loading is cached per (dir, embedding-provider) so repeated searches within a
run don't re-read the index from disk.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from laser_agent.config import Settings, get_settings
from laser_agent.providers.embeddings import get_embedding_provider


class VectorStoreNotFound(RuntimeError):
    """Raised when the FAISS index directory is missing or unreadable."""


def load_ingest_metadata(vectorstore_dir: Path) -> dict:
    """Return the ``ingest_metadata.json`` written by ingest.py, or ``{}`` if absent."""
    path = vectorstore_dir / "ingest_metadata.json"
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


@lru_cache(maxsize=4)
def _load_faiss(vectorstore_dir_str: str, embedding_provider_name: str):
    from langchain_community.vectorstores import FAISS

    vectorstore_dir = Path(vectorstore_dir_str)
    if not vectorstore_dir.exists():
        raise VectorStoreNotFound(
            f"FAISS index not found at '{vectorstore_dir}'. Build it with the repo-root "
            f"`make ingest-generic` (reuse decision, implementation plan §7)."
        )
    embeddings = get_embedding_provider().langchain_embeddings()
    try:
        return FAISS.load_local(
            str(vectorstore_dir),
            embeddings,
            allow_dangerous_deserialization=True,
        )
    except Exception as exc:  # noqa: BLE001 - surface a clear, actionable error
        raise VectorStoreNotFound(
            f"Failed to load FAISS index from '{vectorstore_dir}': {exc}"
        ) from exc


def load_vectorstore(settings: Settings | None = None):
    """Load (and cache) the FAISS vectorstore for the configured directory."""
    settings = settings or get_settings()
    return _load_faiss(str(settings.vectorstore_dir), settings.embedding_provider.lower())
