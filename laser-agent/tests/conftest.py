"""Pytest config — force the offline `fake` LLM provider so unit tests need no network/API key."""

import os

os.environ.setdefault("LASER_AGENT_LLM_PROVIDER", "fake")
