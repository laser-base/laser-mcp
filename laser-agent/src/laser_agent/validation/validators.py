"""Lightweight, side-effect-free code validators (syntax + imports).

These run *without executing* the generated code, so they are safe to run inline in the
workflow. Dry-run execution is the sandbox's job (``sandbox.py``) and is opt-in.
"""

from __future__ import annotations

import ast
import importlib.util

from laser_agent.schemas.validation import ValidationResult


def syntax_check(code: str) -> ValidationResult:
    """Compile the source to catch syntax errors without running it."""
    try:
        compile(code, "<generated>", "exec")
    except SyntaxError as exc:
        return ValidationResult(
            name="syntax_check",
            status="failed",
            message=f"SyntaxError: {exc.msg} (line {exc.lineno})",
            details={"lineno": exc.lineno, "offset": exc.offset},
        )
    return ValidationResult(name="syntax_check", status="passed", message="Python syntax is valid.")


def _top_level_imports(code: str) -> set[str]:
    """Collect top-level package names imported by the code (best effort)."""
    modules: set[str] = set()
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return modules
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


# Standard-library / builtin roots we don't try to resolve as third-party deps.
_STDLIB_HINT = {
    "os", "sys", "json", "math", "random", "re", "pathlib", "itertools", "functools",
    "collections", "typing", "dataclasses", "datetime", "csv", "io", "time", "statistics",
}


def import_check(code: str) -> ValidationResult:
    """Verify imported top-level packages are resolvable in this environment.

    Uses ``importlib.util.find_spec`` (no execution). Missing packages are reported as a
    failure with the offending names, which the repair node can act on.
    """
    missing: list[str] = []
    for mod in sorted(_top_level_imports(code)):
        if mod in _STDLIB_HINT:
            continue
        try:
            if importlib.util.find_spec(mod) is None:
                missing.append(mod)
        except (ModuleNotFoundError, ValueError):
            missing.append(mod)
    if missing:
        return ValidationResult(
            name="import_check",
            status="failed",
            message=f"Unresolvable imports: {', '.join(missing)}",
            details={"missing": missing},
        )
    return ValidationResult(name="import_check", status="passed", message="All imports resolve.")


def validate_code(code: str) -> list[ValidationResult]:
    """Run the inline, non-executing checks in order."""
    results = [syntax_check(code)]
    # Only bother resolving imports if syntax is valid — AST parse would fail otherwise.
    if results[0].status == "passed":
        results.append(import_check(code))
    return results
