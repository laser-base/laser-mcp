"""p18: save/reload/continue — print Saved, Loaded, Final counts."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail
import re

stdout = load_stdout(sys.argv[1])

saved = find_first_number(stdout, r"saved\s+count")
loaded = find_first_number(stdout, r"loaded\s+count")
final = find_first_number(stdout, r"final\s+count")

if saved is None:
    fail("'Saved count' not found in output")
if loaded is None:
    fail("'Loaded count' not found in output")
if final is None:
    fail("'Final count' not found in output")

if abs(saved - loaded) > 1:
    fail(f"Saved count ({int(saved)}) != Loaded count ({int(loaded)}) — reload may have failed")

ok(f"Saved={int(saved)}, Loaded={int(loaded)}, Final={int(final)}")
