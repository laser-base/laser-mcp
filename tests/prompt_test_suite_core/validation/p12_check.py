"""p12: multi-node infections tracked over time — CSV with tick/node/infected columns."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail
from pathlib import Path
import re

out_path = Path(sys.argv[1])
stdout = load_stdout(sys.argv[1])

if not re.search(r"node_infections\.csv", stdout, re.IGNORECASE):
    fail("'node_infections.csv' not mentioned in output")

csv_path = out_path.parent / "node_infections.csv"
if not csv_path.exists():
    fail(f"node_infections.csv not found at {csv_path}")

# Parse CSV and validate structure
lines = csv_path.read_text().strip().splitlines()
if len(lines) < 2:
    fail(f"CSV has only {len(lines)} lines — expected header + data rows")

header = lines[0].lower()
if "tick" not in header or "node" not in header or "infected" not in header:
    fail(f"CSV header missing required columns: {lines[0]}")

# Should have 5 nodes × 30 ticks = 150 data rows
data_rows = len(lines) - 1
if data_rows < 10:
    fail(f"only {data_rows} data rows — expected at least 10 (5 nodes × some ticks)")

# Check that infected counts are non-negative numbers
try:
    infected_col = header.split(",").index("infected")
    values = [float(l.split(",")[infected_col]) for l in lines[1:6]]
    if any(v < 0 for v in values):
        fail(f"negative infected count in CSV: {values}")
except (ValueError, IndexError) as e:
    fail(f"could not parse infected column: {e}")

ok(f"node_infections.csv: {data_rows} rows, header={lines[0]}")
