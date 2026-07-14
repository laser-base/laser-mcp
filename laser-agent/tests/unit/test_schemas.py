"""Unit tests for the typed schemas and status aggregation."""

from laser_agent.schemas.validation import ValidationResult, overall_status


def _r(name, status):
    return ValidationResult(name=name, status=status, message="")


def test_overall_status_empty_is_not_run():
    assert overall_status([]) == "not_run"


def test_overall_status_any_failure_is_failed():
    assert overall_status([_r("a", "passed"), _r("b", "failed")]) == "failed"


def test_overall_status_all_passed():
    assert overall_status([_r("a", "passed"), _r("b", "passed")]) == "passed"


def test_overall_status_passed_plus_not_run_is_partial():
    assert overall_status([_r("a", "passed"), _r("b", "not_run")]) == "partial"
