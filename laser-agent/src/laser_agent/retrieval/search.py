"""RetrievalService — similarity search returning citation-ready RetrievedSource objects."""

from __future__ import annotations

import hashlib

from laser_agent.config import Settings, get_settings
from laser_agent.retrieval.index import load_ingest_metadata, load_vectorstore
from laser_agent.schemas.sources import RetrievedSource


def _section_from_metadata(md: dict) -> str | None:
    """Reconstruct a heading path (h1 > h2 > h3 > h4) from MarkdownHeaderTextSplitter metadata."""
    parts = [md.get(h) for h in ("h1", "h2", "h3", "h4")]
    parts = [p for p in parts if p]
    return " > ".join(parts) if parts else None


class RetrievalService:
    """Wraps the FAISS store; converts langchain Documents into typed sources.

    Matches the interface sketched in the plan (§13): ``search(query, filters) -> list``.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._db = load_vectorstore(self.settings)
        self._meta = load_ingest_metadata(self.settings.vectorstore_dir)

    @property
    def docs_version(self) -> str | None:
        return self._meta.get("docs_version")

    @property
    def chunk_count(self) -> int:
        return int(getattr(self._db.index, "ntotal", 0))

    def search(
        self,
        query: str,
        k: int | None = None,
        filters: dict | None = None,  # noqa: ARG002 - reserved for version/type filtering later
        pinned: bool = False,
    ) -> list[RetrievedSource]:
        k = k or self.settings.retrieval_k
        results: list[RetrievedSource] = []
        for doc, score in self._db.similarity_search_with_score(query, k=k):
            md = doc.metadata or {}
            content = doc.page_content
            source_id = hashlib.sha1(content.encode("utf-8")).hexdigest()[:12]
            results.append(
                RetrievedSource(
                    source_id=source_id,
                    title=_section_from_metadata(md) or md.get("source") or "laser-generic docs",
                    path=md.get("source"),
                    section=_section_from_metadata(md),
                    version=self.docs_version,
                    snippet=content,
                    score=float(score),
                    pinned=pinned,
                )
            )
        return results


def get_retrieval_service(settings: Settings | None = None) -> RetrievalService:
    return RetrievalService(settings)
