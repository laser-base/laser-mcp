"""LangGraph nodes.

Each node takes the current ``LaserAgentState`` and returns a dict of field updates (partial
state), reads explicit fields, writes only what it owns, and accumulates warnings instead of
raising (implementation plan §12.3). LLM and retrieval access go through the provider/service
factories — never a direct SDK import.
"""

from __future__ import annotations

import re

from laser_agent.config import get_settings
from laser_agent.graph.state import LaserAgentState, TaskType
from laser_agent.providers.llm import Message, get_llm_provider
from laser_agent.retrieval.pinned_context import get_pinned_context
from laser_agent.retrieval.search import get_retrieval_service
from laser_agent.schemas.skills import SkillInput
from laser_agent.schemas.sources import RetrievedSource
from laser_agent.skills.registry import get_skill
from laser_agent.validation.validators import validate_code

_CODE_VERBS = ("build", "create", "write", "generate", "simulate", "run", "implement", "add", "make")
# Leading question words / cue phrases that signal a Q&A request even when a code verb
# ("add", "make", ...) appears later, e.g. "How do I add waning immunity?".
_QA_STARTS = ("how", "what", "why", "when", "which", "does", "do", "can", "is", "are", "should")
_QA_PHRASES = ("explain", "difference between", "what's the difference")


# --- intake / classification -------------------------------------------------

def intake_node(state: LaserAgentState) -> dict:
    """Normalize the request. (Kept explicit so future preprocessing has a home.)"""
    return {"user_request": state.user_request.strip()}


def _heuristic_task_type(request: str) -> TaskType:
    r = request.strip().lower()
    first_word = re.split(r"[\s,'?]", r, maxsplit=1)[0] if r else ""
    # Question-form requests are Q&A even if a code verb appears later in the sentence.
    if first_word in _QA_STARTS or any(p in r for p in _QA_PHRASES):
        return "qa"
    wants_project = any(w in r for w in ("project", "runnable project", "set of files", "repo"))
    looks_code = any(w in r for w in _CODE_VERBS)
    if wants_project and looks_code:
        return "model_project"
    if looks_code:
        return "code_snippet"
    return "code_snippet"  # default: the suite's dominant task type


def classify_node(state: LaserAgentState) -> dict:
    """Classify the task. Heuristic-first for determinism; LLM refinement is a later step."""
    task_type = _heuristic_task_type(state.user_request)
    plan = {
        "qa": ["Retrieve relevant docs", "Answer with citations"],
        "code_snippet": ["Retrieve docs + pinned context", "Generate code", "Validate", "Repair if needed"],
        "model_project": ["Retrieve docs + pinned context", "Generate project files", "Validate", "Repair if needed"],
    }[task_type]
    return {"task_type": task_type, "plan": plan}


# --- retrieval ---------------------------------------------------------------

def retrieve_node(state: LaserAgentState) -> dict:
    """Fill pinned context + top-k retrieved sources. Degrades gracefully if the index is absent."""
    try:
        service = get_retrieval_service()
    except Exception as exc:  # noqa: BLE001 - retrieval is best-effort; keep the graph alive
        return {
            "warnings": [
                *state.warnings,
                f"retrieval unavailable ({exc}); proceeding without document context.",
            ]
        }

    pinned = get_pinned_context(service, task_type=state.task_type)
    retrieved = service.search(state.user_request)
    # Citations = everything we actually put in front of the model, deduped by source_id.
    seen: set[str] = set()
    citations: list[RetrievedSource] = []
    for src in [*pinned, *retrieved]:
        if src.source_id not in seen:
            seen.add(src.source_id)
            citations.append(src)
    return {"pinned_context": pinned, "retrieved_sources": retrieved, "citations": citations}


def _format_context(state: LaserAgentState) -> str:
    blocks = []
    for src in state.all_context():
        tag = "PINNED" if src.pinned else "DOC"
        header = f"[{tag} {src.source_id}]" + (f" {src.section}" if src.section else "")
        blocks.append(f"{header}\n{src.snippet}")
    return "\n\n".join(blocks)


# --- generation --------------------------------------------------------------

_CODE_SYSTEM = (
    "You are a LASER generic modeling assistant. Use the documentation context to write a "
    "clean, complete, runnable Python script using the laser-generic library. Import from the "
    "`laser.generic` namespace with dot notation (never `laser_generic`). Never import "
    "`laser.measles`. Consult the PINNED gotchas context for correct import paths, constructor "
    "signatures, and required parameters before writing code. Make reasonable assumptions when "
    "the request is underspecified and note them in comments. Return only the Python script."
)
_QA_SYSTEM = (
    "You are a LASER generic modeling assistant. Answer the question using ONLY the provided "
    "documentation context. Cite the source ids you used inline like [source_id]. If the context "
    "does not contain the answer, say so plainly rather than guessing."
)


def _strip_code_fence(text: str) -> str:
    m = re.search(r"```(?:python)?(.*?)```", text, re.S)
    return m.group(1).strip() if m else text.strip()


def generate_node(state: LaserAgentState) -> dict:
    """Generate an answer (qa) or code (code_snippet / model_project)."""
    llm = get_llm_provider()
    context = _format_context(state)
    system = _QA_SYSTEM if state.task_type == "qa" else _CODE_SYSTEM
    messages: list[Message] = [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Documentation context:\n\n{context}\n\nRequest:\n{state.user_request}"},
    ]
    raw = llm.generate(messages)

    if state.task_type == "qa":
        return {"answer": raw.strip()}
    code = _strip_code_fence(raw)
    return {"generated_code": code, "generated_files": {"model.py": code}}


# --- validation / repair -----------------------------------------------------

def validate_node(state: LaserAgentState) -> dict:
    """Run inline (non-executing) validators on generated code."""
    if not state.generated_code:
        return {}
    return {"validation_results": validate_code(state.generated_code)}


def repair_node(state: LaserAgentState) -> dict:
    """Regenerate code using the failed validation feedback; bump the retry counter."""
    llm = get_llm_provider()
    context = _format_context(state)
    feedback = "\n".join(f"- {r.name}: {r.message}" for r in state.validation_results if r.status == "failed")
    messages: list[Message] = [
        {"role": "system", "content": _CODE_SYSTEM},
        {
            "role": "user",
            "content": (
                f"Documentation context:\n\n{context}\n\nRequest:\n{state.user_request}\n\n"
                f"The previous attempt failed validation:\n{feedback}\n\n"
                f"Previous code:\n```python\n{state.generated_code}\n```\n\n"
                "Return a corrected, complete Python script."
            ),
        },
    ]
    code = _strip_code_fence(llm.generate(messages))
    return {"generated_code": code, "generated_files": {"model.py": code}, "retry_count": state.retry_count + 1}


# --- assembly ----------------------------------------------------------------

def finalize_node(state: LaserAgentState) -> dict:
    """Assemble the final human-facing response with citations, assumptions, and status."""
    from laser_agent.schemas.validation import overall_status
    from laser_agent.validation.reports import render_validation_report

    parts: list[str] = []
    if state.task_type == "qa":
        parts.append(state.answer or "(no answer generated)")
    else:
        parts.append("```python")
        parts.append(state.generated_code or "# (no code generated)")
        parts.append("```")
        parts.append("")
        parts.append(render_validation_report(state.validation_results))

    if state.citations:
        parts.append("\n### Sources")
        for src in state.citations[:10]:
            label = src.section or src.title
            parts.append(f"- [{src.source_id}] {label}" + (f" (v{src.version})" if src.version else ""))

    if state.assumptions:
        parts.append("\n### Assumptions")
        parts.extend(f"- {a}" for a in state.assumptions)

    if state.warnings:
        parts.append("\n### Warnings")
        parts.extend(f"- {w}" for w in state.warnings)

    status = overall_status(state.validation_results) if state.task_type != "qa" else "not_run"
    parts.append(f"\n_Validation status: {status}_")
    return {"final_response": "\n".join(parts)}


# --- capability routing + placeholder skills (plan §6.3, §7, §13.3) ----------
# M1 lands the extension points as real graph nodes without changing behavior: the default
# capability_route is empty, so the router sends every request straight to finalize — the exact
# M0 thin path (retrieve→generate→validate→[repair]→finalize). Future milestones populate
# capability_route (e.g. code_quality, documentation) and these nodes run their skills.

def capability_router_node(state: LaserAgentState) -> dict:
    """Decide which capability branches run beyond the core RAG path.

    M1: no capabilities are auto-selected — we respect any route a caller/test pre-set, else
    stay on the core path. The decision is recorded as an inspectable trace entry (not hidden
    reasoning — plan §10.3)."""
    route = list(state.capability_route)
    note = ", ".join(route) if route else "core only (no extra capabilities)"
    return {"decision_trace": [*state.decision_trace, f"capability_router: {note}"]}


def _run_capability(state: LaserAgentState, capability: str, report_field: str | None = None) -> dict:
    """Run one registered capability skill if it's on the route; otherwise no-op.

    Writes a ``SkillResult`` + a decision-trace entry, and optionally mirrors the result into a
    dedicated report field. Placeholders return ``not_run`` honestly."""
    if capability not in state.capability_route:
        return {}
    skill = get_skill(capability)
    if skill is None:
        return {"decision_trace": [*state.decision_trace, f"{capability}: no skill registered (skipped)"]}
    result = skill.run(
        SkillInput(
            user_request=state.user_request,
            task_type=state.task_type,
            files=state.generated_files,
            sources=state.all_context(),
            validation_results=state.validation_results,
        )
    )
    updates: dict = {
        "skill_results": [*state.skill_results, result],
        "decision_trace": [*state.decision_trace, f"{capability}: {result.status} — {result.summary}"],
    }
    if report_field:
        updates[report_field] = result.model_dump()
    return updates


def code_quality_evaluator_node(state: LaserAgentState) -> dict:
    return _run_capability(state, "code_quality", "code_quality_report")


def documentation_generator_node(state: LaserAgentState) -> dict:
    return _run_capability(state, "documentation", "documentation_report")


def documentation_quality_node(state: LaserAgentState) -> dict:
    return _run_capability(state, "documentation_quality")


def model_builder_node(state: LaserAgentState) -> dict:
    return _run_capability(state, "model_builder")


def calibration_router_node(state: LaserAgentState) -> dict:
    return _run_capability(state, "calibration", "calibration_report")


# --- routing -----------------------------------------------------------------

def route_after_generate(state: LaserAgentState) -> str:
    return "validate" if state.task_type in ("code_snippet", "model_project") else "capabilities"


def route_after_validate(state: LaserAgentState) -> str:
    failed = any(r.status == "failed" for r in state.validation_results)
    if failed and state.retry_count < get_settings().max_repair_retries:
        return "repair"
    return "capabilities"


def route_after_router(state: LaserAgentState) -> str:
    """Empty route → straight to finalize (M0 thin path). Otherwise run the capability chain."""
    return "capabilities" if state.capability_route else "finalize"
