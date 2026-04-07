"""p03: binary state flip prob 0.1, 50 steps — fraction should converge near 0.5."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import find_numbers, strip_progress_bars, ok, fail
from pathlib import Path
import re

text = Path(sys.argv[1]).read_text()

# Extract stdout (may be absent if script wrote only to a file)
m = re.search(r"=== stdout ===(.*?)(?:=== stderr ===|=== exit code:)", text, re.DOTALL)
stdout = m.group(1) if m else ""
stdout = strip_progress_bars(stdout)

# Collect lines with step data from stdout
lines = [l for l in stdout.splitlines() if re.search(r"\d", l) and not re.search(r"exit|stdout|stderr", l)]

# If stdout has useful data, validate it
if len(lines) >= 10:
    # Extract all fractions (0.xx values) from the last line — avoid "state 1" etc.
    import re as _re
    fracs_on_last = [float(m) for m in _re.findall(r"0\.\d+", lines[-1])]
    if not fracs_on_last:
        # Fall back to first number on line that looks like a fraction
        numbers = find_numbers(lines[-1])
        fracs_on_last = [n for n in numbers if 0.0 < n < 1.0]
    if not fracs_on_last:
        fail("no fraction (0.xx) found on final output line")
    last_frac = fracs_on_last[0]
    if not (0.35 <= last_frac <= 0.65):
        fail(f"final fraction = {last_frac:.3f}, expected near 0.5 (equilibrium)")
    ok(f"{len(lines)} timestep lines, final fraction = {last_frac:.3f}")

# Fallback: check if results were written to a CSV in the output dir
out_dir = Path(sys.argv[1]).parent
csv_files = list(out_dir.glob("*.csv"))
if csv_files:
    csv_text = csv_files[0].read_text()
    csv_lines = [l for l in csv_text.splitlines() if re.search(r"\d", l)]
    if len(csv_lines) >= 10:
        try:
            last_vals = [float(x) for x in csv_lines[-1].split(",") if re.match(r"[\d.]+", x)]
            frac = last_vals[-1] if last_vals else None
            if frac is not None and 0.35 <= frac <= 0.65:
                ok(f"results in CSV ({csv_files[0].name}), final fraction ≈ {frac:.3f}")
        except ValueError:
            pass

fail("could not find 50-step fraction data in stdout or CSV")
