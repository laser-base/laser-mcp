"""p16: two-cluster scenario, biweekly, 5 years — save attack-rate heatmap PNG."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import attempt_cwd_for, fail, load_stdout, ok, png_exists

stdout = load_stdout(sys.argv[1])
tests_dir = Path(__file__).parent.parent.parent
found, info = png_exists(stdout, cwd=[attempt_cwd_for(sys.argv[1]), tests_dir])
if not found:
    fail(info)
ok(f"PNG exists: {info}")
