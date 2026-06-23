# category: behavioral
"""p12: pre-outbreak herd immunity — ~80% immunized (> threshold for R0=2.5)
markedly reduces the attack rate vs no vaccination."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

no_vax = find_first_number(stdout, r"attack\s+rate\s+no\s+vaccine")
with_vax = find_first_number(stdout, r"attack\s+rate\s+with\s+vaccine")

if no_vax is None or with_vax is None:
    fail(f"could not parse both attack rates (no={no_vax}, with={with_vax})")
# Normalize any percentages to fractions for a fair comparison.
if no_vax > 1.0:
    no_vax /= 100.0
if with_vax > 1.0:
    with_vax /= 100.0
for name, v in (("no vaccine", no_vax), ("with vaccine", with_vax)):
    if not (0.0 <= v <= 1.0):
        fail(f"attack rate {name} = {v}, expected a fraction in [0, 1]")
if no_vax <= 0.5:
    fail(f"baseline (no vaccine) attack rate = {no_vax:.3f}; expected a large outbreak (> 0.5)")
if not (with_vax < no_vax):
    fail(f"immunization did not reduce attack rate: with={with_vax:.3f} not < no={no_vax:.3f}")
# ~80% pre-immunized is above the herd-immunity threshold for R0=2.5, so the
# fraction of the whole population ever infected should be markedly lower.
if with_vax >= 0.6:
    fail(f"with-vaccine attack rate = {with_vax:.3f} — expected a much smaller outbreak "
         f"(< 0.6) when ~80% are immunized before it starts")

ok(f"attack rate no vaccine = {no_vax:.3f}, with vaccine = {with_vax:.3f} (herd immunity)")
