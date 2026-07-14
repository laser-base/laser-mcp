"""Retrieved-source schema — citation-ready evidence returned by the retrieval service."""

from __future__ import annotations

from pydantic import BaseModel


class RetrievedSource(BaseModel):
    """A single retrieved chunk with enough metadata to cite it.

    Mirrors implementation plan §6.3 / §7.2. ``version`` is left ``None`` (not guessed) when
    unknown, per the retrieval guideline "if a source version is unknown, mark it unknown".
    """

    source_id: str
    title: str
    path: str | None = None
    section: str | None = None
    url: str | None = None
    version: str | None = None
    snippet: str
    score: float | None = None
    pinned: bool = False
