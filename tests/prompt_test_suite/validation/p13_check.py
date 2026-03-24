"""p13: endemic 500K, seasonal, 10 years — annual peaks and biennial ratio."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

stdout = load_stdout(sys.argv[1])

# Extract all "peak I = N" values
peaks = [int(x) for x in re.findall(r"peak\s+I\s*=\s*(\d+)", stdout, re.IGNORECASE)]
if not peaks:
    # Fallback: any line with "Year N: N" or "annual peak"
    peaks = [int(x) for x in re.findall(r"year\s+\d+[^\d]*(\d+)", stdout, re.IGNORECASE)]

if not peaks:
    fail("no annual peak values found in output")
if all(p == 0 for p in peaks):
    fail(f"all annual peaks are 0 — model likely not seeded correctly: {peaks}")

# Biennial ratio must be finite
ratio_strs = re.findall(r"biennial\s+ratio[^\d]*(\d+(?:\.\d+)?|inf)", stdout, re.IGNORECASE)
for r in ratio_strs:
    if r.lower() == "inf":
        fail("biennial ratio = inf — all peaks are 0 in at least one year")

ok(f"{len(peaks)} annual peaks, max = {max(peaks)}, non-zero = {sum(p > 0 for p in peaks)}")
