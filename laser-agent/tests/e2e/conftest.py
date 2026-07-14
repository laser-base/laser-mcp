"""E2E fixtures: persist each agent run's artifacts to tests/e2e/output/<timestamp>/.

Gives a durable record (answer/code/validation report/full state) instead of just pytest
pass/fail. The output directory is created lazily (only when a test records something) and its
path is printed in the terminal summary so it's easy to find.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

_OUTPUT_ROOT = Path(__file__).parent / "output"
# Populated when the session fixture first runs, read back in the terminal-summary hook.
_created: dict[str, Path | None] = {"path": None}


@pytest.fixture(scope="session")
def e2e_output_dir() -> Path:
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    d = _OUTPUT_ROOT / ts
    d.mkdir(parents=True, exist_ok=True)
    _created["path"] = d
    return d


@pytest.fixture
def record(e2e_output_dir: Path):
    """Return ``record(name, state)`` that writes a run's artifacts under the session dir.

    Writes three files per run:
      - ``<name>.md``   — the human-facing final response (answer/code + validation + sources)
      - ``<name>.json`` — the full structured LaserAgentState (citations, validation, warnings)
      - ``<name>.py``   — the generated code, if the task produced any
    Call it BEFORE assertions so artifacts persist even when a check fails.
    """

    def _record(name: str, state) -> Path:
        (e2e_output_dir / f"{name}.md").write_text(state.final_response or "", encoding="utf-8")
        (e2e_output_dir / f"{name}.json").write_text(state.model_dump_json(indent=2), encoding="utf-8")
        if getattr(state, "generated_code", None):
            (e2e_output_dir / f"{name}.py").write_text(state.generated_code, encoding="utf-8")
        return e2e_output_dir

    return _record


def pytest_terminal_summary(terminalreporter, exitstatus, config):  # noqa: ARG001
    if _created["path"] is not None:
        terminalreporter.write_sep("-", f"e2e artifacts written to: {_created['path']}")
