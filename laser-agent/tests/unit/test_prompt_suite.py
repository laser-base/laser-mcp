"""The prompt-suite harness discovers the existing 21-prompt generic suite in place."""

from laser_agent.validation.prompt_suite import discover_cases


def test_discovers_all_generic_prompts():
    cases = discover_cases()
    labels = {c.label for c in cases}
    # The generic suite is 21 prompts (p01–p21); see CLAUDE.md / suite README.
    assert len(cases) == 21
    assert "p01" in labels and "p21" in labels


def test_cases_carry_category_tags():
    cases = {c.label: c for c in discover_cases()}
    assert cases["p01"].category == "sanity"
    assert cases["p11"].category == "behavioral"
    assert cases["p18"].category == "integration-spatial"
