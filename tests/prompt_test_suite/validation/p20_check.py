"""p20: 3-model comparison (ABM/biweekly/compartmental), multiprocessing — PNG + 3 peaks."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import attempt_cwd_for, fail, load_stdout, ok, png_exists

stdout = load_stdout(sys.argv[1])

# Check PNG saved (per-attempt cwd first, then tests/ for legacy hardcoded paths)
tests_dir = Path(__file__).parent.parent.parent
found, info = png_exists(stdout, cwd=[attempt_cwd_for(sys.argv[1]), tests_dir])
if not found:
    fail(f"comparison PNG not saved: {info}")

# Check 3 peak values
peaks = re.findall(r"peak\s+infectious[^\d]*(\d+)", stdout, re.IGNORECASE)
if len(peaks) < 3:
    # Fallback: look for model-labelled lines with numbers
    peaks = re.findall(
        r"(?:ABM|biweekly|compartmental)[^\d]*(\d+)",
        stdout, re.IGNORECASE
    )
if len(peaks) < 3:
    fail(f"expected 3 peak values (one per model), found {len(peaks)}")

vals = [int(p) for p in peaks[:3]]
if any(v <= 0 for v in vals):
    fail(f"one or more peak values = 0: {vals}")

ok(f"PNG saved, 3 peaks: {vals}")
