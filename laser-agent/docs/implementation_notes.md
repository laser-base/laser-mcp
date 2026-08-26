# Implementation Notes

## Milestone 0 — Foundation (complete)

Delivered the foundation skeleton for the Option A LASER Agent. All M0 acceptance criteria met.

### What was built

| Area | Module(s) | Notes |
|---|---|---|
| Package + config | `pyproject.toml`, `config.py` | Editable install; env-driven settings; provider selection |
| **Provider abstraction** | `providers/llm.py`, `providers/embeddings.py` | `LLMProvider` / `EmbeddingProvider` protocols. LLM backed by **LiteLLM** (multi-backend: OpenAI/Anthropic/Bedrock/Vertex/Ollama, chosen by the model string) + a `fake` LLM for offline runs. Embeddings stay OpenAI (the FAISS index is OpenAI-embedded; second embedder is M5). **Nothing downstream imports an LLM SDK directly, and LiteLLM stays behind the seam so we don't trade vendor lock-in for library lock-in.** |
| Typed schemas | `schemas/{sources,artifacts,validation}.py`, `graph/state.py` | `RetrievedSource`, `GeneratedArtifact`, `ValidationResult`, `LaserAgentState` (plan §6.3/§8.4) |
| LangGraph workflow | `graph/{nodes,workflow}.py` | intake → classify → retrieve → generate → [validate → (repair)\*] → finalize; QA skips validation |
| Retrieval (reuse) | `retrieval/{index,search,pinned_context,ingest}.py` | Loads the existing `vectorstore_generic/` FAISS index; pinned context guarantees the gotchas page; `ingest.py` delegates to repo-root `ingest.py` |
| Validation | `validation/{validators,sandbox,prompt_suite,reports}.py` | Inline syntax/import checks (no execution); opt-in subprocess dry-run; harness that discovers the 21-prompt suite in place |
| Artifacts | `artifacts/manifest.py` | Minimal manifest; M3 expands to full project layout |
| Delivery | `app/{runner,api}.py` | CLI `laser-agent`; `handle_request()` placeholder for the M1 API/MCP adapter |
| Tests + CI | `tests/unit/*`, `tests/e2e/*`, `verify.py`, `eval.py`, `.github/workflows/laser-agent-ci.yml` | 14 offline unit tests + reuse/wiring checks (`make verify-agent`); real end-to-end (`make test-agent-e2e`, needs a key); **agent suite eval** (`make eval-agent`) — drives the agent over the 21 prompts (generate→execute→`pXX_check.py`) with retries and a scored summary; CI runs the offline unit tests + suite discovery |

### Acceptance criteria — status

- ✅ A developer can run ingestion locally — `retrieval/ingest.py` delegates to the existing pipeline.
- ✅ A developer can run the 21-prompt suite locally — discovered/validated via `validation/prompt_suite.py` (drives the existing validators in place).
- ✅ A minimal LangGraph workflow accepts a request and returns a structured response — verified offline (`fake`) and against real OpenAI (QA + code-gen).
- ✅ Provider selected via config, not hardcoded — the entire graph runs on `LASER_AGENT_LLM_PROVIDER=fake` with no code change.

### Verified end-to-end (manual)

- Offline (`fake` provider): graph completes, retrieval still loads the FAISS index, validation honestly fails on the non-code stub.
- Real QA: grounded answer on waning immunity → SIRS/SEIRS, inline `[source_id]` citations matching the Sources list, `not_run` status.
- Real code-gen: valid `laser.generic` SIR script, syntax + import checks **passed**.
- Agent suite eval (`make eval-agent`) confirms the generate→execute→`pXX_check.py`→retry loop.
  **M0 baseline: 14/21 (67%)** (3 attempts, gpt-5-mini). Failures are context/retrieval gaps
  (results-access gotcha, `BirthsByCBR` `pyramid`, spatial no-spread) → M1 target. The canonical
  results log (per-prompt table, failure taxonomy, fix targets, and future re-baselines) lives
  in **`tests/evals/README.md`** — update that after each eval run, not here.

### Deliberate M0 scope limits (for M1+)

- **Classifier is heuristic**, not LLM-driven (deterministic, offline-testable). M1 can add LLM refinement.
- **LLM backend chosen by config/model-string via LiteLLM**; only OpenAI (`gpt-5-mini`) exercised so far. A non-OpenAI backend is validated end-to-end in M5.
- **Validation is inline-only by default** (syntax + import); dry-run execution exists (`sandbox.py`) but is opt-in and not yet wired into the graph — that's M2.
- **Repair loop is wired** but only reacts to syntax/import failures so far; task-specific (suite) validation feedback into repair is M2.
- **`api.py` is a placeholder** — no web framework pulled in yet (M1).
- **Embedding provider is OpenAI-only** — the existing index is OpenAI-embedded, and the query-time embedder must match the index-time one, so it can't be swapped without re-ingesting. Decided to leave for M5; intended approach is to back the seam with langchain `init_embeddings` + a re-ingest step (no new dependency, no wrapper — FAISS consumes a langchain `Embeddings` object directly).

### Gotchas encountered

- Repo `.venv` is uv-managed and has **no `pip`** — use `uv pip install -e laser-agent --python .venv/Scripts/python.exe`.
- litellm **1.92.0 is published sdist-only** and its sdist is a mixed Python/Rust project, so building it needs a Rust toolchain and fails on stock Windows/CI. Fixed durably by excluding it in `pyproject.toml` (`litellm>=1.50,!=1.92.0`) so every installer resolves to the latest wheel-having version (1.91.3) with no special flags — protects both the uv dev flow and the pip-based CI.
- Classifier: "How do I **add** …" must classify as QA, not code — question-word-first rule beats the code-verb match.

## Milestone 1 — Retrieval Parity & Workflow Expansion (complete)

Closed the M0 retrieval/context gap and laid the workflow extension points. Suite score
**14/21 → 18/21 (86%)**; first-attempt quality **14% → 38%**. Design in
`Design/laser_agent_implementation_plan.md` §"Milestone 1"; results in `tests/evals/README.md`.

### What was built

| Group | Area | Module(s) | Notes |
|---|---|---|---|
| A | **Retrieval parity** | `retrieval/pinned_context.py` | Ported the MCP server's **16 anchor queries** (from `main_generic.py`) at k=3, replacing M0's 3 thin anchors. Code-gen assembles ~43 pinned chunks (was ≤6). This is the single change that fixed 6 of 7 M0 never-passers. |
| A | Per-task retrieval profiles | `retrieval/pinned_context.py`, `graph/nodes.py` | `anchors_for(task_type)`: code/model get the full set, QA gets a lean 2-anchor set; `retrieve_node` passes `state.task_type`. |
| A | Retrieval-debug report | `retrieval/debug.py`, `eval.py` | `build_retrieval_debug(state)` → per-attempt `*.retrieval.json` (query, pinned/top-k hits, unique-chunk count, evidence-present flags, missing-evidence). Enables per-prompt failure attribution. |
| A | Regression tests | `tests/unit/test_pinned_context.py` | Offline (real index, skips if absent): code-gen pinned set is thick and carries the results-access + `BirthsByCBR(pyramid=)` evidence; QA stays lean. |
| B | State extension | `graph/state.py` | Added `capability_route`, `skill_results`, `code_quality_report`, `documentation_report`, `calibration_report`, `decision_trace`, `artifact_manifest` (add-only; M0 fields untouched). |
| B | Skill schema + registry | `schemas/skills.py`, `skills/{__init__,base,registry}.py` | `SkillInput`/`SkillResult`, `Skill` protocol, `PlaceholderSkill`, name→skill registry seeded with 5 placeholders. |
| B | Placeholder capability nodes + routing | `graph/nodes.py`, `graph/workflow.py` | `capability_router_node` + `code_quality_evaluator`/`documentation_generator`/`documentation_quality`/`model_builder`/`calibration_router` nodes, wired as a chain that converges on `finalize`. Default (empty) route reproduces the M0 thin path exactly. |
| C | Plugin integration prep | `skills/code_quality/`, `skills/documentation/`, `docs/skill_integration.md` | Extracted the `project-improver` quality rubric + prompt into backend assets; documentation standards seeded from the `documented` metric anchors. Design-only (placeholders at runtime); documents the shared-source-of-truth model. |

### Acceptance criteria — status

- ✅ Suite score improves materially from 14/21 → **18/21**.
- ✅ Every failed prompt is attributable via the retrieval-debug report (p10/p17/p19 are all
  generation/execution errors with the expected evidence present in context — not retrieval gaps).
- ✅ Pinned context is no longer thin (16 anchors, ~43 chunks, gotchas + results-access + API notes).
- ✅ Graph has explicit extension points for code quality, documentation, model building, calibration.
- ✅ M0 thin path runs without regression (default empty route → retrieve→generate→validate→repair→finalize).
- ✅ Claude-plugin integration designed, not required at runtime (backend imports no plugin).

### Known residuals (→ M2)

- **3 execution-error failures per run**, but **which 3 varies** — two full re-runs both scored
  18/21 and failed different prompts (run 1: p10, p17, p19; run 2: p07, p16, p17). Only p17
  (2-patch spatial) fails in both. Confirmed **retry variance, not a stable regression**: the
  union (p07, p10, p16, p17, p19) are all `LaserFrame`/`MigrationComponent` `AttributeError`s or
  wrong-output cases, with the expected evidence present in context. They survive because the
  agent's own repair loop only reacts to inline syntax/import checks — execution errors are retried
  by the eval harness, not self-repaired. **M2** wires `validation/sandbox.py` `dry_run` into
  `validate_node` (and should consider re-retrieving on repair, as the MCP server does per attempt).
- Capability nodes are **placeholders** (return `not_run`); real code-quality/documentation
  skills are M2.

### Gotchas encountered (M1)

- `retrieval/pinned_context.py` imports `TaskType` from `graph.state` for profile keying — no
  import cycle (`graph.state` imports only `schemas`), but keep retrieval free of other `graph`
  imports.
- New skill `.md` rubrics are loaded at runtime, so they're declared in `pyproject.toml`
  `package-data` (wheel builds) — editable installs read them from disk.
