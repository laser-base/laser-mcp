# category: functional-feature
"""p10: ConstantPopVitalDynamics — total population conserved while an epidemic runs."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

POP = 200_000
stdout = strip_progress_bars(load_stdout(sys.argv[1]))

initial = find_first_number(stdout, r"initial\s+population")
final = find_first_number(stdout, r"final\s+population")
peak = find_first_number(stdout, r"peak\s+infectious")
births = find_first_number(stdout, r"births")
deaths = find_first_number(stdout, r"deaths")

if initial is None or final is None:
    fail(f"could not parse populations (initial={initial}, final={final})")
if peak is None:
    fail("no 'Peak infectious' value found in output")
if births is None or deaths is None:
    fail(f"could not parse births/deaths (births={births}, deaths={deaths})")
if initial <= 0 or final <= 0:
    fail(f"non-positive population (initial={initial}, final={final})")
# Model must build the requested population.
if abs(initial - POP) / POP > 0.01:
    fail(f"initial population = {int(initial)}, expected ~{POP}")
# Constant-population vital dynamics: births balance deaths, so the total should
# stay within a few percent over the run.
drift = abs(final - initial) / initial
if drift > 0.05:
    fail(f"population not conserved: initial={int(initial)} final={int(final)} "
         f"(drift {drift:.1%} > 5%) — constant-population vital dynamics should hold it constant")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0 (an epidemic should occur)")
# Vital dynamics must actually run: a plain SIR with no births/deaths keeps the
# population constant too, so require real turnover — births and deaths both
# positive and roughly balanced (that is what keeps the total constant).
if births <= 0 or deaths <= 0:
    fail(f"births={int(births)}, deaths={int(deaths)}: both must be > 0 "
         f"(a plain SIR with no vital dynamics reports 0/0 and must fail)")
balance = abs(births - deaths) / max(births, deaths)
if balance > 0.1:
    fail(f"births={int(births)} vs deaths={int(deaths)} not balanced "
         f"(imbalance {balance:.1%} > 10%) — they should be roughly equal")

ok(f"population conserved: {int(initial)} -> {int(final)} (drift {drift:.2%}); "
   f"peak infectious = {int(peak)}; births={int(births)} deaths={int(deaths)}")
