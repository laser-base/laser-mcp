"""Provider abstraction — the anti-lock-in seam (implementation plan §13, Milestone 0).

No node, retrieval, or validation code should import an SDK directly; they go through these
factories. Swapping providers is a config change (``LASER_AGENT_LLM_PROVIDER`` etc.), not a
code change.
"""

from laser_agent.providers.embeddings import EmbeddingProvider, get_embedding_provider
from laser_agent.providers.llm import LLMProvider, Message, get_llm_provider

__all__ = [
    "EmbeddingProvider",
    "LLMProvider",
    "Message",
    "get_embedding_provider",
    "get_llm_provider",
]
