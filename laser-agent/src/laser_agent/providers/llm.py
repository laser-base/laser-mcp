"""LLM provider abstraction.

The seam we own is the ``LLMProvider`` protocol (``generate(messages) -> str``) plus the
config-driven factory. Concrete providers plug in behind it, so no node/retrieval/validation
code imports an LLM SDK directly — swapping backends is a config change, not a code change.

Multi-backend routing is delegated to **LiteLLM** rather than hand-written per-vendor adapters:
one ``LiteLLMProvider`` reaches OpenAI, Anthropic, Bedrock, Vertex, Azure, local Ollama, etc.,
selected by the model string (``gpt-5-mini``, ``anthropic/claude-...``, ``bedrock/...``). This
keeps LiteLLM *behind* our interface, so we don't trade vendor lock-in for library lock-in.

A ``fake`` provider is included so the workflow runs offline (CI, unit tests) with no API key.
"""

from __future__ import annotations

from typing import Protocol, TypedDict, runtime_checkable

from laser_agent.config import Settings, get_settings


class Message(TypedDict):
    role: str  # "system" | "user" | "assistant"
    content: str


@runtime_checkable
class LLMProvider(Protocol):
    name: str

    def generate(self, messages: list[Message], **kwargs) -> str:
        """Return the assistant completion for a chat-style message list."""
        ...


class LiteLLMProvider:
    """Multi-backend provider via LiteLLM. The backend is chosen by the model string.

    Examples of ``model``: ``gpt-5-mini`` (OpenAI), ``anthropic/claude-sonnet-5``,
    ``bedrock/anthropic.claude-3-5-sonnet``, ``ollama/llama3``. LiteLLM reads the relevant
    credentials from the environment (e.g. ``OPENAI_API_KEY``, ``ANTHROPIC_API_KEY``).
    """

    name = "litellm"

    def __init__(self, model: str) -> None:
        import litellm  # imported lazily so the `fake` provider needs no litellm config

        # Silently drop kwargs a given backend doesn't support, so the same call works across
        # providers with differing parameter surfaces.
        litellm.drop_params = True
        litellm.suppress_debug_info = True
        self._litellm = litellm
        self.model = model

    def generate(self, messages: list[Message], **kwargs) -> str:
        resp = self._litellm.completion(model=self.model, messages=list(messages), **kwargs)
        return (resp.choices[0].message.content or "").strip()


class FakeLLMProvider:
    """Deterministic offline provider for tests / CI.

    Not a real model — it echoes a structured stub so the graph can run end to end without
    network access. Classification falls back to a heuristic in the node, so this provider
    only needs to return *something* non-empty.
    """

    name = "fake"

    def __init__(self, model: str = "fake") -> None:
        self.model = model

    def generate(self, messages: list[Message], **kwargs) -> str:
        user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return f"[fake:{self.model}] stub response for request:\n{user[:500]}"


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    settings = settings or get_settings()
    choice = settings.llm_provider.lower()
    # "openai" is accepted as a friendly alias — LiteLLM routes to OpenAI via the model string.
    if choice in ("litellm", "openai"):
        return LiteLLMProvider(model=settings.generation_model)
    if choice == "fake":
        return FakeLLMProvider(model=settings.generation_model)
    raise ValueError(
        f"Unknown LASER_AGENT_LLM_PROVIDER={choice!r}. Supported: 'litellm' (default), 'fake'. "
        "Pick the backend via GENERATION_MODEL (e.g. 'gpt-5-mini', 'anthropic/claude-sonnet-5')."
    )
