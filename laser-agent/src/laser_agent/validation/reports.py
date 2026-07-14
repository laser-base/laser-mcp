"""Render a human-readable validation report from structured results."""

from __future__ import annotations

from laser_agent.schemas.validation import ValidationResult, overall_status

_GLYPH = {"passed": "✓", "failed": "✗", "partial": "◐", "not_run": "·"}


def render_validation_report(results: list[ValidationResult]) -> str:
    """Markdown validation report ending with an explicit overall status line (plan §8.3)."""
    status = overall_status(results)
    lines = ["## Validation report", "", f"**Overall: {status.upper()}**", ""]
    if not results:
        lines.append("_No validation checks were run._")
    else:
        for r in results:
            lines.append(f"- {_GLYPH.get(r.status, '?')} **{r.name}** — {r.status}: {r.message}")
    return "\n".join(lines)
