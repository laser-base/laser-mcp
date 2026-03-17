# Prompt Unit Test Re-Run Instructions

## One-line instruction to reproduce

> "Using global python3.11 and the jenner-measles-mcp-beta MCP server, regenerate all 5 simple prompt unit tests from their prompts and report first-run results without iteration."

---

## What this does

1. Uses `mcp__jenner-measles-mcp-beta__generate_code` for all code generation
2. Uses `/usr/bin/python3.11` (global, **not** venv) to run scripts
3. Sends one prompt per test to the MCP server (all 5 in parallel)
4. Saves each returned script to `gen_test_N.py` before running (per memory rule)
5. Runs each script once and reports output — no iteration, no fixing

---

## The 5 prompts (one per test)

### Prompt design principle
Prompts are written as a researcher would describe their goal — no class names, no import paths.
Single node only. No vital dynamics.

### Test 1 — Define a study site
```
I want to model measles in a single community of 10,000 people with no vaccination. Create a laser-measles scenario representing this community and print its data.
```

### Test 2 — Minimal ABM run
```
I want to simulate a measles outbreak in a single unvaccinated community of 10,000 people using an agent-based model. Run the simulation for 20 days and show me the state of the population at the end.
```

### Test 3 — ABM with state tracking
```
I want to simulate a measles outbreak in a single unvaccinated community of 10,000 people using an agent-based model for 50 days. Track and print the number of susceptible, infectious, and recovered individuals at the final timestep.
```

### Test 4 — Biweekly model
```
I want to run a fast biweekly measles model for a single unvaccinated community of 50,000 people over one year. Print the number of susceptible and infectious people at the end of the simulation.
```

### Test 5 — Daily SEIR model
```
I want to run a daily SEIR measles model for a single unvaccinated community of 50,000 people for one year. Print the final susceptible, exposed, infectious, and recovered counts.
```

---

## Output files

Generated scripts are saved as:
- `mcp_documentation_tests/gen_test_1.py`
- `mcp_documentation_tests/gen_test_2.py`
- `mcp_documentation_tests/gen_test_3.py`
- `mcp_documentation_tests/gen_test_4.py`
- `mcp_documentation_tests/gen_test_5.py`

---

## Run command

```bash
cd /home/jbloedow/LASER/laser-mcp/mcp_documentation_tests
for t in gen_test_1.py gen_test_2.py gen_test_3.py gen_test_4.py gen_test_5.py; do
  echo ""; echo "=== $t ==="
  /usr/bin/python3.11 $t 2>&1 | head -30
done
```

---

## Run results (2026-03-17) — simple researcher prompts, beta v0.3.17a/d

All 5 FAILED. See RERUN file history for details.

**Root cause**: RAG retrieval for natural-language prompts ("Give me code to...") was returning
intro/marketing chunks instead of code examples. The LLM had no working API patterns in context
and either hallucinated or refused.

---

## Key fixes applied (2026-03-17) — shipped as v0.3.17f

### 1. Removed two-pass strict-rules generate_code
The STRICT RULES system prompt (especially rule 6: "if documentation is insufficient, explain what
is missing") combined with incomplete retrieval caused the model to produce refusal-style code.
Replaced with a simple single-pass prompt: "write clean, complete, runnable scripts following
the patterns shown in the documentation examples."
Old version parked as `generate_code_strict()` in main_measles.py.

### 2. Anchor-based retrieval
Natural-language user prompts have low semantic similarity to documentation examples.
Fixed by adding 3 hardcoded anchor queries that always retrieve foundational chunks:
- Scenario DataFrame schema and `single_patch_scenario` usage
- `ABMModel` + `ABMParams` + component assembly pattern
- Hello-world tutorial (`NoBirthsProcess`, `InfectionSeedingProcess`, `InfectionProcess`, `StateTracker`)

These are merged with the user's semantic query, giving the LLM the correct scaffold every time.

### 3. Cleaned up `laser_measles` ghost package
Found two stale editable-install artifacts (`src/laser_measles/` and `~/.local/.../laser_measles/`)
left over from the `laser_measles` → `laser.measles` rename. Removed both.
`import laser_measles` now correctly raises `ModuleNotFoundError`.

---

## First passing run (2026-03-17) — v0.3.17f

Prompt: "Give me laser-measles code to run a basic model for a year with 10,000 people in a single node."

Generated code used:
- `from laser.measles.scenarios.synthetic import single_patch_scenario` ✅ correct import
- `ABMModel`, `ABMParams`, `add_component` pattern ✅ correct API
- `InfectionSeedingProcess`, `InfectionProcess`, `CaseSurveillanceTracker` ✅ correct components
- `context_chunks_retrieved: 13` (up from 7 with no anchors)

Run result: ✅ PASS — 365 ticks, 10,000 agents, clean exit

Remaining gap: `InfectionSeedingProcess` needs explicit seeding params to actually infect anyone —
the model ran but no outbreak occurred. Structure is correct; output needs improvement.
