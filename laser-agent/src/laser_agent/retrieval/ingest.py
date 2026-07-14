"""Ingestion entry point for the agent — delegates to the repo-root ``ingest.py``.

Reuse decision (implementation plan §7): we do not reimplement ingestion in M0. The existing
header-aware Markdown/PDF/HTML ingestion at the repo root is the single source of truth. This
module just exposes it under the package namespace so callers have one import path, and future
metadata enrichment (§7.2) can wrap it here without forking the original.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from laser_agent.config import get_settings


def _load_root_ingest():
    root_ingest = get_settings().repo_root / "ingest.py"
    spec = importlib.util.spec_from_file_location("_laser_root_ingest", root_ingest)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"Could not load repo-root ingest.py at {root_ingest}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ingest(source_path: str, persist_dir: str) -> None:
    """Ingest ``source_path`` into a FAISS index at ``persist_dir`` via the root pipeline."""
    _load_root_ingest().ingest(source_path, persist_dir)


def ingest_generic() -> None:
    """Convenience: (re)ingest laser-generic.md into the configured vectorstore dir."""
    settings = get_settings()
    ingest(str(settings.repo_root / "laser-generic.md"), str(settings.vectorstore_dir))


if __name__ == "__main__":  # pragma: no cover
    ingest_generic()
