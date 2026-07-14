"""Validation-result schema and status aggregation (implementation plan §8.4)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ValidationStatus = Literal["passed", "partial", "failed", "not_run"]


class ValidationResult(BaseModel):
    """Result of one validation check (syntax, import, dry-run, task-specific, ...)."""

    name: str
    status: ValidationStatus
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


def overall_status(results: list[ValidationResult]) -> ValidationStatus:
    """Collapse individual check results into a single honest status.

    - no checks run          -> ``not_run``
    - any failed             -> ``failed``   (never hide a failure — plan §12.1)
    - all passed             -> ``passed``
    - mix of passed/not_run  -> ``partial``
    """
    if not results:
        return "not_run"
    statuses = {r.status for r in results}
    if "failed" in statuses:
        return "failed"
    if statuses == {"passed"}:
        return "passed"
    if statuses <= {"passed", "not_run"} and "passed" in statuses:
        return "partial"
    return "not_run"
