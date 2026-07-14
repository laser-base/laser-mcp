"""Unit tests for the inline (non-executing) code validators."""

from laser_agent.validation.validators import import_check, syntax_check, validate_code


def test_syntax_check_passes_on_valid_code():
    assert syntax_check("x = 1 + 1\nprint(x)\n").status == "passed"


def test_syntax_check_fails_on_broken_code():
    res = syntax_check("def f(:\n    pass\n")
    assert res.status == "failed"
    assert "SyntaxError" in res.message


def test_import_check_flags_missing_package():
    res = import_check("import definitely_not_a_real_package_xyz\n")
    assert res.status == "failed"
    assert "definitely_not_a_real_package_xyz" in res.message


def test_import_check_passes_on_stdlib():
    assert import_check("import os, sys, json\n").status == "passed"


def test_validate_code_short_circuits_on_syntax_error():
    results = validate_code("def f(:\n")
    assert len(results) == 1  # import_check skipped when syntax fails
    assert results[0].status == "failed"
