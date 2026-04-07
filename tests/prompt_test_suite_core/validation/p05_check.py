"""p05: SI model, 1% initially infected, spread over 50 steps — infected count must grow."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, find_numbers, ok, fail
import re

stdout = load_stdout(sys.argv[1])

# Look for total infected or final infected count
infected = find_first_number(stdout, r"(?:total\s+infected|infected\s+after|final\s+infected)")
if infected is None:
    # Fall back: last number in output
    nums = find_numbers(stdout)
    infected = nums[-1] if nums else None

if infected is None:
    fail("no infected count found in output")

# With infection probability depending on infected fraction, spread should occur well beyond 1%
# Population typically 100K or 1K; just check it grew above initial 1%
pop = find_first_number(stdout, r"(?:total\s+population|population)")
if pop and pop > 0:
    frac = infected / pop
    if frac < 0.02:
        fail(f"infected fraction = {frac:.3f} — disease did not spread beyond initial 1%")
    ok(f"infected = {int(infected)} / {int(pop)} = {frac:.1%}")
else:
    if infected <= 0:
        fail(f"infected count = {infected}, expected > 0")
    ok(f"infected count = {int(infected)}")
