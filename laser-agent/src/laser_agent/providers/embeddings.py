"""Embedding provider abstraction.

The existing ``vectorstore_generic/`` FAISS index was built with OpenAI embeddings, so the
retrieval layer needs a langchain-compatible embeddings object to query it. The provider
exposes ``langchain_embeddings()`` for that, plus a plain ``embed()`` for future use.

Deliberately OpenAI-only for now (decided for M0). Unlike the LLM, the embedding backend is
coupled to the index: the query-time embedder must match the one that built the index, so a
different embedder can't be swapped in at runtime — it requires re-ingesting the corpus.
**M5 plan:** back this seam with langchain ``init_embeddings`` (returns a langchain
``Embeddings`` object directly, no wrapper, no new dependency) and pair provider changes with a
re-ingest step. See implementation plan §7 / Milestone 5.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from laser_agent.config import Settings, get_settings


@runtime_checkable
class EmbeddingProvider(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts."""
        ...

    def langchain_embeddings(self):
        """Return a langchain ``Embeddings`` instance for FAISS load/query."""
        ...


class OpenAIEmbeddingProvider:
    name = "openai"

    def __init__(self, model: str) -> None:
        from langchain_openai import OpenAIEmbeddings

        self.model = model
        self._lc = OpenAIEmbeddings(model=model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._lc.embed_documents(texts)

    def langchain_embeddings(self):
        return self._lc


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    settings = settings or get_settings()
    choice = settings.embedding_provider.lower()
    if choice == "openai":
        return OpenAIEmbeddingProvider(model=settings.embedding_model)
    raise ValueError(
        f"Unknown LASER_AGENT_EMBEDDING_PROVIDER={choice!r}. Supported: 'openai'. "
        "(A non-OpenAI provider is Milestone 5 hardening; the existing FAISS index is "
        "OpenAI-embedded, so querying it requires a matching embedder.)"
    )
