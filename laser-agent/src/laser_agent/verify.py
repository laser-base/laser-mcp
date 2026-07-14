"""Offline reuse/wiring checks for `make verify-agent` (Tier 2).

Confirms the agent is wired to the *existing* repo assets rather than a fresh copy — without
needing an API key or network. Reads the FAISS index file directly (via faiss) so it does not
construct the OpenAI embedder. Exits non-zero if any check fails.

Pairs with the offline unit tests (Tier 1); together they are `make verify-agent`.
"""

from __future__ import annotations

import json
import sys

from laser_agent.config import get_settings


def _check(label: str, ok: bool, detail: str) -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}: {detail}")
    return ok


def main() -> int:
    settings = get_settings()
    results: list[bool] = []

    print("Reuse checks (offline, no API key):")

    # 1) Config resolves to the existing repo-root vectorstore, and the agent reads the SAME
    #    FAISS index the existing ingest.py built (chunk count matches its metadata).
    vs_dir = settings.vectorstore_dir
    meta_path = vs_dir / "ingest_metadata.json"
    index_path = vs_dir / "index.faiss"
    try:
        meta = json.loads(meta_path.read_text())
        import faiss

        ntotal = faiss.read_index(str(index_path)).ntotal
        expected = meta.get("chunk_count")
        results.append(
            _check(
                "reuses existing FAISS index (no re-ingest)",
                ntotal == expected,
                f"{vs_dir.name}/index.faiss ntotal={ntotal} == ingest_metadata chunk_count={expected} "
                f"(docs v{meta.get('docs_version')}, embedder {meta.get('embedding_model')})",
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(_check("reuses existing FAISS index", False, f"could not read index: {exc}"))

    # 2) The 21-prompt suite is discovered in place (not copied into the package).
    try:
        from laser_agent.validation.prompt_suite import discover_cases, suite_dir

        cases = discover_cases()
        cats = sorted({c.category for c in cases})
        results.append(
            _check(
                "reuses the 21-prompt suite in place",
                len(cases) == 21,
                f"{len(cases)} cases from {suite_dir()} (categories: {', '.join(cats)})",
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(_check("reuses the 21-prompt suite", False, str(exc)))

    # 3) Ingestion delegates to the repo-root ingest.py (chunking not reimplemented).
    try:
        from laser_agent.retrieval.ingest import _load_root_ingest

        mod = _load_root_ingest()
        root_ok = mod.__file__ == str(settings.repo_root / "ingest.py") and hasattr(mod, "ingest")
        results.append(_check("delegates ingestion to repo-root ingest.py", root_ok, mod.__file__))
    except Exception as exc:  # noqa: BLE001
        results.append(_check("delegates ingestion to repo-root ingest.py", False, str(exc)))

    passed = all(results)
    print(f"\nReuse checks: {sum(results)}/{len(results)} passed.")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
