"""p19: squash recovered agents — before count > after count."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

before = find_first_number(stdout, r"before\s+squash")
after = find_first_number(stdout, r"after\s+squash")

if before is None:
    fail("'Before squash' count not found in output")
if after is None:
    fail("'After squash' count not found in output")

if after >= before:
    fail(f"after ({int(after)}) >= before ({int(before)}) — squash did not remove agents")

removed = before - after
ok(f"squashed {int(removed)} agents: {int(before)} → {int(after)}")
