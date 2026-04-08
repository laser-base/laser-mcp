"""p13: migration between nodes — CSV with tick/node/infected, infection must spread."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail
from pathlib import Path
import re

out_path = Path(sys.argv[1])
stdout = load_stdout(sys.argv[1])

if not re.search(r"migration_results\.csv", stdout, re.IGNORECASE):
    fail("'migration_results.csv' not mentioned in output")

csv_path = out_path.parent / "migration_results.csv"
if not csv_path.exists():
    fail(f"migration_results.csv not found at {csv_path}")

lines = csv_path.read_text().strip().splitlines()
if len(lines) < 2:
    fail(f"CSV has only {len(lines)} lines")

header = lines[0].lower()
if "tick" not in header or "node" not in header or "infected" not in header:
    fail(f"CSV header missing required columns: {lines[0]}")

data_rows = len(lines) - 1
if data_rows < 10:
    fail(f"only {data_rows} data rows — expected at least 10")

# Check infection spread: total infected in last tick > 0
try:
    cols = header.split(",")
    tick_col = cols.index("tick")
    infected_col = cols.index("infected")
    last_tick_val = lines[-1].split(",")[tick_col]
    last_tick_rows = [l for l in lines[1:] if l.split(",")[tick_col] == last_tick_val]
    total_infected = sum(float(l.split(",")[infected_col]) for l in last_tick_rows)
    if total_infected <= 0:
        fail(f"total infected at final tick = {total_infected} — infection may not be spreading")
except (ValueError, IndexError) as e:
    fail(f"could not parse CSV: {e}")

ok(f"migration_results.csv: {data_rows} rows, final tick total infected={int(total_infected)}")
