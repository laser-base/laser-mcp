#!/usr/bin/env bash
# run_suite.sh — two-phase iterative test suite with smoke gate
#
# Phase 1 (SMOKE): run a small representative subset with retry.
#   - If smoke falls below threshold, stop and report failure.
# Phase 2 (FULL):  run the remaining prompts with retry.
#   - Results from both phases are combined into a final report.
#
# Usage:
#   ./run_suite.sh [--server URL] [--python PATH] [--max-iter N] [--smoke-threshold N]
#
# Defaults:
#   --server           http://localhost:9766/mcp
#   --python           /usr/bin/python3.11
#   --max-iter         3
#   --smoke-threshold  5   (out of 6 smoke prompts must pass to continue)

set -uo pipefail

SERVER="http://localhost:9766/mcp"
PYTHON="/usr/bin/python3.11"
MAX_ITER=3
SMOKE_THRESHOLD=5

while [[ $# -gt 0 ]]; do
  case "$1" in
    --server)           SERVER="$2";           shift 2 ;;
    --python)           PYTHON="$2";           shift 2 ;;
    --max-iter)         MAX_ITER="$2";         shift 2 ;;
    --smoke-threshold)  SMOKE_THRESHOLD="$2";  shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

SMOKE_PROMPTS="p01,p02,p04,p07,p08,p13"
FULL_PROMPTS="p03,p05,p06,p09,p10,p11,p12,p14,p15,p16,p17,p18,p19,p20"

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")
BASE_OUT="prompt_test_suite/output/suite_${TIMESTAMP}"
SMOKE_OUT="${BASE_OUT}/smoke"
FULL_OUT="${BASE_OUT}/full"

mkdir -p "$SMOKE_OUT" "$FULL_OUT"

echo "════════════════════════════════════════════════════════════"
echo "TEST SUITE  —  $(date)"
echo "Server:     $SERVER"
echo "Max iter:   $MAX_ITER per prompt"
echo "Output:     $BASE_OUT"
echo "════════════════════════════════════════════════════════════"

# ── Phase 1: SMOKE ──────────────────────────────────────────────

echo ""
echo "┌─ PHASE 1: SMOKE (${SMOKE_PROMPTS})"
echo ""

python3.11 iterative_test_runner.py \
    --server "$SERVER" \
    --python "$PYTHON" \
    --max-iter "$MAX_ITER" \
    --prompts "$SMOKE_PROMPTS" \
    --out-dir "$SMOKE_OUT" \
    --label "SMOKE" \
    2>&1 | tee "${BASE_OUT}/smoke.log"

SMOKE_RC=${PIPESTATUS[0]}

# Parse totals from runner output
SMOKE_PASSED=$(grep "__TOTALS__" "${BASE_OUT}/smoke.log" | grep -o 'passed=[0-9]*' | cut -d= -f2 || echo 0)
SMOKE_TOTAL=$(grep "__TOTALS__" "${BASE_OUT}/smoke.log" | grep -o 'total=[0-9]*' | cut -d= -f2 || echo 6)

echo ""
echo "└─ SMOKE RESULT: ${SMOKE_PASSED}/${SMOKE_TOTAL} passed"

if [ "${SMOKE_PASSED:-0}" -lt "$SMOKE_THRESHOLD" ]; then
    echo ""
    echo "❌ SMOKE GATE FAILED (${SMOKE_PASSED}/${SMOKE_TOTAL} < threshold ${SMOKE_THRESHOLD})"
    echo "   Skipping full suite. Fix smoke failures before proceeding."
    echo ""
    python3.11 - "$SMOKE_OUT/iterative_summary.json" << 'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
if not p.exists():
    print("(no smoke summary available)")
    sys.exit(0)
results = json.loads(p.read_text())
results.sort(key=lambda r: r["label"])
print(f"{'Prompt':<8} {'Result':<8} {'Attempts':<10} {'Error sequence'}")
print("─" * 70)
for r in results:
    status = "PASS" if r["passed"] else "FAIL"
    att_str = f"{r['passed_on_attempt']}/{r['attempts_taken']}" if r["passed"] else f"-/{r['attempts_taken']}"
    seq = r.get("error_sequence", [])
    seq_str = " → ".join(seq[:-1] + ["✅"]) if r["passed"] else " → ".join(seq)
    print(f"{r['label']:<8} {status:<8} {att_str:<10} {seq_str}")
PYEOF
    exit 1
fi

echo "✅ SMOKE GATE PASSED — continuing to full suite"

# ── Phase 2: FULL (remaining prompts) ───────────────────────────

echo ""
echo "┌─ PHASE 2: FULL (${FULL_PROMPTS})"
echo ""

python3.11 iterative_test_runner.py \
    --server "$SERVER" \
    --python "$PYTHON" \
    --max-iter "$MAX_ITER" \
    --prompts "$FULL_PROMPTS" \
    --out-dir "$FULL_OUT" \
    --label "FULL" \
    2>&1 | tee "${BASE_OUT}/full.log"

FULL_RC=${PIPESTATUS[0]}

FULL_PASSED=$(grep "__TOTALS__" "${BASE_OUT}/full.log" | grep -o 'passed=[0-9]*' | cut -d= -f2 || echo 0)
FULL_TOTAL=$(grep "__TOTALS__" "${BASE_OUT}/full.log" | grep -o 'total=[0-9]*' | cut -d= -f2 || echo 14)

echo ""
echo "└─ FULL RESULT: ${FULL_PASSED}/${FULL_TOTAL} passed"

# ── Combined report ──────────────────────────────────────────────

echo ""
echo "════════════════════════════════════════════════════════════"
echo "COMBINED REPORT"
echo "════════════════════════════════════════════════════════════"

python3.11 - "$SMOKE_OUT/iterative_summary.json" "$FULL_OUT/iterative_summary.json" << 'PYEOF'
import json, sys
from pathlib import Path

results = []
for path in sys.argv[1:]:
    p = Path(path)
    if p.exists():
        results.extend(json.loads(p.read_text()))

results.sort(key=lambda r: r["label"])

passed_1    = [r for r in results if r["passed"] and r["passed_on_attempt"] == 1]
passed_retry = [r for r in results if r["passed"] and r.get("passed_on_attempt", 0) > 1]
never        = [r for r in results if not r["passed"]]

print(f"{'Prompt':<8} {'Result':<8} {'Attempts':<10} {'Error sequence'}")
print("─" * 70)
for r in results:
    status = "PASS" if r["passed"] else "FAIL"
    atts = r.get("passed_on_attempt")
    att_str = f"{atts}/{r['attempts_taken']}" if r["passed"] else f"-/{r['attempts_taken']}"
    seq = r.get("error_sequence", [])
    if r["passed"]:
        seq_str = " → ".join(seq[:-1] + ["✅"])
    else:
        seq_str = " → ".join(seq)
    print(f"{r['label']:<8} {status:<8} {att_str:<10} {seq_str}")

print("─" * 70)
print(f"Pass on attempt 1:  {len(passed_1):>3} / {len(results)}")
print(f"Pass after retry:   {len(passed_retry):>3} / {len(results)}")
print(f"Never passed:       {len(never):>3} / {len(results)}")
print(f"Total passed:       {len(passed_1)+len(passed_retry):>3} / {len(results)}")

if never:
    print("\nPersistent failures:")
    for r in never:
        print(f"  {r['label']}: {' → '.join(r.get('error_sequence', []))}")
PYEOF

TOTAL_PASSED=$((${SMOKE_PASSED:-0} + ${FULL_PASSED:-0}))
TOTAL_ALL=20

echo ""
echo "Overall: ${TOTAL_PASSED}/${TOTAL_ALL} passed"
echo "Output:  ${BASE_OUT}"

if [ $TOTAL_PASSED -ge 18 ]; then
    exit 0
else
    exit 1
fi
