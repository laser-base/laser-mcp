"""p10: age + susceptibility properties, infection prob depends on susceptibility."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail
import re

stdout = load_stdout(sys.argv[1])

has_age = bool(re.search(r"age", stdout, re.IGNORECASE))
has_susc = bool(re.search(r"susceptib", stdout, re.IGNORECASE))

if not has_age:
    fail("no mention of 'age' in output — age property may not be used")
if not has_susc:
    fail("no mention of 'susceptibility' in output — susceptibility property may not be used")

ok("age and susceptibility both present in output")
