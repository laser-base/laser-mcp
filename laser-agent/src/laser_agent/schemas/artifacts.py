"""Generated-artifact schema (implementation plan §6.3 / §9)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class GeneratedArtifact(BaseModel):
    """A single generated output file or in-memory blob.

    ``artifact_type`` is a free-form tag such as ``code``, ``readme``, ``config``,
    ``validation_report``, ``sources``. ``content`` may be ``None`` when the artifact is
    only referenced by ``path`` on disk.
    """

    artifact_type: str
    path: str
    content: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
