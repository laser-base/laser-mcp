#!/usr/bin/env python3
"""
concat_mkdocs.py — convert the laser-measles MkDocs HTML build to a single markdown file.

Reads from a MkDocs HTML output directory, extracts main content from each page,
converts executed Jupyter notebooks to text, and writes a single combined.md.

Usage:
    python concat_mkdocs.py <mkdocs_site_dir> <executed_notebooks_dir> <output_file>

Example:
    python concat_mkdocs.py ../laser-measles/dist/mkdocs /tmp/executed_tutorials combined_mkdocs.md
"""

import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup
import markdownify


def extract_markdown(html_path: Path) -> str:
    """Extract main content from a MkDocs HTML page and convert to markdown."""
    text = html_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(text, "html.parser")

    # MkDocs Material puts content in article or div[role=main]
    content = (
        soup.find("article")
        or soup.find("div", role="main")
        or soup.find("div", {"class": "md-content"})
        or soup.find("body")
    )
    if content is None:
        return ""

    # Strip navigation, sidebars, search, footer, and breadcrumbs
    for tag in content.find_all(["nav", "footer", "script", "style"]):
        tag.decompose()
    for tag in content.find_all(class_=["md-nav", "md-sidebar", "md-search",
                                        "md-header", "md-footer", "headerlink",
                                        "md-breadcrumb"]):
        tag.decompose()

    # Fix MkDocs syntax-highlighted code blocks: rendered as a two-column table
    # (class="highlighttable") with line numbers in td.linenos and code in td.code.
    # markdownify converts these to garbled markdown tables. Replace each table
    # with just the <pre><code> from the code cell before markdownify runs.
    for table in content.find_all("table", class_="highlighttable"):
        code_td = table.find("td", class_="code")
        if code_td:
            pre = code_td.find("pre")
            if pre:
                table.replace_with(pre)
            else:
                table.decompose()
        else:
            table.decompose()

    md = markdownify.markdownify(
        str(content),
        heading_style=markdownify.ATX,
        code_language="python",
        strip=["a"],
    )

    # Collapse 3+ blank lines to 2
    md = re.sub(r'\n{3,}', '\n\n', md)
    return md.strip()


def notebook_to_markdown(nb_path: Path) -> str:
    """Convert an executed Jupyter notebook to plain markdown.

    Markdown cells are included as-is.
    Code cells are included as fenced Python blocks.
    Text outputs are included inline after the code fence.
    Image outputs (plots) are skipped.
    """
    with open(nb_path, encoding="utf-8") as f:
        nb = json.load(f)

    parts = []
    for cell in nb["cells"]:
        if cell["cell_type"] == "markdown":
            src = "".join(cell["source"])
            if src.strip():
                parts.append(src.strip())
        elif cell["cell_type"] == "code":
            src = "".join(cell["source"]).strip()
            if not src:
                continue
            parts.append(f"```python\n{src}\n```")
            for output in cell.get("outputs", []):
                otype = output.get("output_type", "")
                if otype in ("stream", "execute_result", "display_data"):
                    text = output.get("text") or output.get("data", {}).get("text/plain", [])
                    if isinstance(text, list):
                        text = "".join(text)
                    if text and text.strip():
                        # Skip lines that look like progress bars or pure decorative output
                        cleaned = re.sub(r'<[^>]+>', '', text).strip()
                        if cleaned:
                            # Annotate Polars schema output that shows i64 for integer columns:
                            # tutorial notebooks use untyped construction so schemas print i64,
                            # but laser-measles requires Int32. Warn the LLM inline.
                            if re.search(r'┆\s*i64\s*┆|┆\s*i64\s*│|│\s*i64\s*┆|│\s*i64\s*│', cleaned):
                                cleaned += "\n# NOTE: 'i64' shown above reflects untyped tutorial code. laser-measles requires Int32 for integer columns (pop, etc.) and str for id."
                            parts.append(f"```\n{cleaned}\n```")

    md = "\n\n".join(parts)
    md = re.sub(r'\n{3,}', '\n\n', md)
    return md.strip()


def get_reference_pages(base: Path):
    """Return all reference index.html pages, excluding /base/ subdirs."""
    ref_dir = base / "reference"
    if not ref_dir.exists():
        return []
    pages = sorted(ref_dir.rglob("index.html"))
    # Exclude pages under /base/ directories and base_* subdirectories (internal base classes)
    def is_base(p: Path) -> bool:
        parts = p.relative_to(ref_dir).parts
        return any(part == "base" or part.startswith("base_") for part in parts[:-1])  # exclude index.html itself
    return [p for p in pages if not is_base(p)]


def concat(mkdocs_dir: str, notebooks_dir: str, output_file: str):
    base = Path(mkdocs_dir)
    nb_dir = Path(notebooks_dir)

    # Main narrative pages
    main_pages = [
        base / "index.html",
        base / "install" / "index.html",
        base / "usage" / "index.html",
    ]

    # Tutorial notebooks (executed), in logical order
    tutorial_names = [
        "tut_quickstart_hello_world",
        "tut_basic_model",
        "tut_model_structure",
        "tut_abm_intro",
        "tut_scenarios",
        "tut_creating_component",
        "tut_abm_vital_dynamics",
        "tut_spatial_mixing",
        "tut_pydantic_component_parameters",
        "tut_state_arrays",
        "tut_random_numbers",
        "tut_vaccination",
        "tut_traveling_waves",
    ]

    # Reference pages (all public, excluding /base/)
    ref_pages = get_reference_pages(base)

    # Minimum content length to include a section (filters empty module-index headings)
    MIN_SECTION_CHARS = 150

    # Static dtype correction note — injected before tutorials so it precedes any
    # notebook output that shows i64 Polars schemas (which reflect the notebook's
    # untyped np.array construction and would mislead the LLM into using Int64).
    _DTYPE_NOTE = """\
## Important: Polars dtype and id field requirements for laser-measles scenarios

**Rule 1 — `id` must be a string**, not an integer. Use `"patch_0"`, `"node_1"`, etc.

**Rule 2 — `pop` (and all integer columns) must be `Int32`**, not the default `Int64`.
Using `Int64` raises: `Polars dtype Int64 does not match model field type`.

```python
import numpy as np, polars as pl

# WRONG — integer id and Int64 pop (Python list literals create Int64):
scenario = pl.DataFrame({
    "id":  [0, 1, 2],                      # Int64 — will fail schema validation
    "pop": [100_000, 80_000, 60_000],       # Int64 — will fail schema validation
    "lat": [0.0, 1.0, 2.0],
    "lon": [0.0, 1.0, 2.0],
    "mcv1": [0.85, 0.85, 0.85],
})

# CORRECT — string id and explicit Int32 pop:
scenario = pl.DataFrame({
    "id":  ["patch_0", "patch_1", "patch_2"],          # str — required
    "pop": np.array([100_000, 80_000, 60_000], dtype=np.int32),  # Int32 — required
    "lat": [0.0, 1.0, 2.0],
    "lon": [0.0, 1.0, 2.0],
    "mcv1": [0.85, 0.85, 0.85],
})

# Alternative — build with lists then cast:
scenario = pl.DataFrame({
    "id":  ["patch_0", "patch_1", "patch_2"],
    "pop": [100_000, 80_000, 60_000],
    "lat": [0.0, 1.0, 2.0],
    "lon": [0.0, 1.0, 2.0],
    "mcv1": [0.85, 0.85, 0.85],
}).with_columns(pl.col("pop").cast(pl.Int32))
```

Note: tutorial output may show `pop: i64` in schema printouts — this reflects untyped
construction in the tutorial source code and is incorrect. Always use `Int32` for `pop`.
The `single_patch_scenario()` and `two_patch_scenario()` helpers handle dtypes correctly
and are the safest way to build scenarios.
"""

    parts = []
    included = 0
    skipped = 0

    print("=== Main pages ===")
    for path in main_pages:
        if not path.exists():
            print(f"  skip (not found): {path.relative_to(base)}")
            skipped += 1
            continue
        md = extract_markdown(path)
        if md and len(md) >= MIN_SECTION_CHARS:
            parts.append(f"\n\n---\n<!-- {path.relative_to(base)} -->\n\n{md}")
            print(f"  ok: {path.relative_to(base)}")
            included += 1
        elif md:
            print(f"  skip (too short, {len(md)} chars): {path.relative_to(base)}")
            skipped += 1

    _COMPONENT_NOTE = """\
## Important: Adding components to laser-measles models

**Prefer `model.add_component(CLASS)` over `create_component`** — it is simpler and works
for all three model types (ABMModel, BiweeklyModel, CompartmentalModel).

```python
# PREFERRED — add_component handles both parameterless and parameterized components:
model.add_component(NoBirthsProcess)                        # no params needed
model.add_component(InfectionProcess)
model.add_component(StateTracker, StateTrackerParams(...))  # with params

# ALSO VALID — create_component, but ONLY importable from laser.measles top level:
from laser.measles import create_component   # CORRECT import path
# NEVER: from laser.measles.abm import create_component      ← ImportError
# NEVER: from laser.measles.biweekly import create_component ← ImportError
# NEVER: from laser.measles.compartmental import create_component ← ImportError
```

The full component assembly pattern for BiweeklyModel:

```python
from laser.measles.biweekly import (
    BiweeklyModel, BiweeklyParams,
    InitializeEquilibriumStatesProcess, ImportationPressureProcess,
    VitalDynamicsProcess, InfectionProcess, StateTracker,
)
model = BiweeklyModel(scenario, params)   # params is a BiweeklyParams instance
model.add_component(InitializeEquilibriumStatesProcess)
model.add_component(ImportationPressureProcess)
model.add_component(VitalDynamicsProcess)
model.add_component(InfectionProcess)
model.add_component(StateTracker)
model.run()
```
"""

    _PARAMS_IMPORT_NOTE = """\
## Important: Importing model-specific params and components

**InfectionParams, SIACalendarParams, NoBirthsProcess and similar classes are
model-specific** — each model type (ABM, Biweekly, Compartmental) has its own version
with different fields. Import them from the model submodule, not from
`laser.measles` or `laser.measles.components`.

Verified working imports (tested against installed package):

```python
# ABM model — import from laser.measles.abm:
from laser.measles.abm import (
    ABMModel, ABMParams,
    InfectionProcess, InfectionParams,
    InfectionSeedingProcess, InfectionSeedingParams,
    NoBirthsProcess, NoBirthsParams,
    VitalDynamicsProcess, VitalDynamicsParams,
    SIACalendarProcess, SIACalendarParams,
    StateTracker, StateTrackerParams,
    InitializeEquilibriumStatesProcess, InitializeEquilibriumStatesParams,
    ImportationPressureProcess, ImportationPressureParams,
)

# Biweekly model — import from laser.measles.biweekly:
from laser.measles.biweekly import (
    BiweeklyModel, BiweeklyParams,
    InfectionProcess, InfectionParams,
    ImportationPressureProcess, ImportationPressureParams,
    VitalDynamicsProcess, VitalDynamicsParams,
    SIACalendarProcess, SIACalendarParams,
    StateTracker, StateTrackerParams,
    InitializeEquilibriumStatesProcess, InitializeEquilibriumStatesParams,
)

# Compartmental model — import from laser.measles.compartmental:
from laser.measles.compartmental import (
    CompartmentalModel, CompartmentalParams,
    InfectionProcess, InfectionParams,
    VitalDynamicsProcess, VitalDynamicsParams,
    StateTracker, StateTrackerParams,
    InitializeEquilibriumStatesProcess, InitializeEquilibriumStatesParams,
)

# Scenario helpers live at the TOP LEVEL only:
from laser.measles import single_patch_scenario, two_patch_scenario, two_cluster_scenario

# NEVER import model-specific params from the shared package:
# WRONG: from laser.measles.components import InfectionParams    <- ImportError
# WRONG: from laser.measles import InfectionParams               <- ImportError
# WRONG: from laser.measles.components import SIACalendarProcess <- ImportError
# WRONG: laser.measles.components.NoBirthsProcess(...)           <- AttributeError
# WRONG: from laser.measles.abm import single_patch_scenario     <- ImportError
```
"""

    # Inject dtype note before tutorials so it is present in the vectorstore context
    parts.append(f"\n\n---\n<!-- dtype-note -->\n\n{_DTYPE_NOTE.strip()}")
    parts.append(f"\n\n---\n<!-- component-note -->\n\n{_COMPONENT_NOTE.strip()}")
    parts.append(f"\n\n---\n<!-- params-import-note -->\n\n{_PARAMS_IMPORT_NOTE.strip()}")
    included += 2
    print("\n  injected: dtype correction note")
    print("  injected: component/create_component note")

    print("\n=== Tutorials (executed notebooks) ===")
    for name in tutorial_names:
        nb_path = nb_dir / f"{name}.ipynb"
        if not nb_path.exists():
            print(f"  skip (not found): {name}.ipynb")
            skipped += 1
            continue
        md = notebook_to_markdown(nb_path)
        if md and len(md) >= MIN_SECTION_CHARS:
            parts.append(f"\n\n---\n<!-- tutorials/{name} -->\n\n{md}")
            print(f"  ok: {name}.ipynb")
            included += 1
        elif md:
            print(f"  skip (too short, {len(md)} chars): {name}.ipynb")
            skipped += 1

    print("\n=== Reference pages (excluding /base/) ===")
    for path in ref_pages:
        rel = path.relative_to(base)
        md = extract_markdown(path)
        if md and len(md) >= MIN_SECTION_CHARS:
            parts.append(f"\n\n---\n<!-- {rel} -->\n\n{md}")
            print(f"  ok: {rel}")
            included += 1
        elif md:
            print(f"  skip (too short, {len(md)} chars): {rel}")
            skipped += 1
        else:
            skipped += 1

    output = Path(output_file)
    output.write_text("\n".join(parts), encoding="utf-8")
    print(f"\nWrote {included} sections ({skipped} skipped) -> {output_file}")
    print(f"Output size: {output.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python concat_mkdocs.py <mkdocs_site_dir> <executed_notebooks_dir> <output_file>")
        sys.exit(1)
    concat(sys.argv[1], sys.argv[2], sys.argv[3])
