"""Retrieval service — wraps the existing FAISS vectorstore behind a stable interface.

Reuse decision (implementation plan §7): this builds on the existing ``ingest.py`` and
``vectorstore_generic/`` rather than reimplementing ingestion. Orchestration depends only on
the ``RetrievalService`` interface, so the backend can evolve (hybrid retrieval, reranking)
without touching the graph.
"""

from laser_agent.retrieval.pinned_context import get_pinned_context
from laser_agent.retrieval.search import RetrievalService, get_retrieval_service

__all__ = ["RetrievalService", "get_retrieval_service", "get_pinned_context"]
