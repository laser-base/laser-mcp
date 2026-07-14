"""Central configuration for the LASER Agent.

Everything that could vary between environments — provider selection, model names, the
vectorstore location, retry budget — is resolved here from environment variables so no
downstream module hardcodes a vendor or a path. See the provider-abstraction requirement in
the implementation plan (§13, Milestone 0).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# Load .env from the repo root if present (OPENAI_API_KEY etc.), mirroring the existing
# main_generic.py / ingest.py behavior. Safe no-op if python-dotenv is unavailable.
try:  # pragma: no cover - trivial
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass


def _repo_root() -> Path:
    """Resolve the laser-mcp repo root.

    This file lives at ``laser-mcp/laser-agent/src/laser_agent/config.py``; the repo root is
    four parents up. The existing ``vectorstore_generic/`` FAISS index lives there and is
    reused as the initial retrieval backend (implementation plan §7 reuse decision).
    """
    return Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    # --- provider selection (the anti-lock-in switch) ---
    # llm_provider: "litellm" (multi-backend, default) or "fake" (offline). The actual LLM
    # backend is chosen by generation_model (e.g. "gpt-5-mini", "anthropic/claude-sonnet-5").
    llm_provider: str = field(default_factory=lambda: os.environ.get("LASER_AGENT_LLM_PROVIDER", "litellm"))
    embedding_provider: str = field(
        default_factory=lambda: os.environ.get("LASER_AGENT_EMBEDDING_PROVIDER", "openai")
    )

    # --- model names (defaults mirror the existing jenner-generic-mcp server) ---
    generation_model: str = field(default_factory=lambda: os.environ.get("GENERATION_MODEL", "gpt-5-mini"))
    embedding_model: str = field(default_factory=lambda: os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small"))

    # --- retrieval backend ---
    vectorstore_dir: Path = field(
        default_factory=lambda: Path(
            os.environ.get("LASER_AGENT_VECTORSTORE_DIR", str(_repo_root() / "vectorstore_generic"))
        )
    )
    retrieval_k: int = field(default_factory=lambda: int(os.environ.get("LASER_AGENT_RETRIEVAL_K", "5")))

    # --- workflow ---
    max_repair_retries: int = field(default_factory=lambda: int(os.environ.get("LASER_AGENT_MAX_RETRIES", "2")))

    @property
    def repo_root(self) -> Path:
        return _repo_root()


def get_settings() -> Settings:
    """Return a fresh Settings snapshot (reads env at call time)."""
    return Settings()
