#!/usr/bin/env bash
# run_suite.sh — two-phase iterative test suite with smoke gate
#
# Phase 1 (SMOKE): run a small representative subset with retry.
#   If smoke falls below threshold, stop and report failure.
# Phase 2 (FULL):  run the remaining prompts with retry.
#   Results from both phases are combined into a final report.
#
# Usage:
#   ./run_suite.sh [--suite measles|core|generic] [--phase smoke|full|both]
#                  [--continue <suite-dir>]
#                  [--server URL] [--python PATH]
#                  [--max-iter N] [--smoke-threshold N] [--force]
#
# Suite defaults:
#   measles: --server http://localhost:9766/mcp  suite-dir prompt_test_suite_measles/
#   core:    --server http://localhost:9765/mcp  suite-dir prompt_test_suite_core/
#   generic: --server http://localhost:9767/mcp  suite-dir prompt_test_suite_generic/ (6-prompt smoke suite)
#
# --phase smoke            runs only the smoke prompts; exits 0 if ≥ threshold, 1 otherwise
# --phase full             runs only the full prompts (skips smoke gate)
# --phase both             (default) smoke gate → full → combined report
# --continue <suite-dir>   with --phase full: pull prior smoke results from
#                          <suite-dir>/smoke/ for the combined report

set -uo pipefail

# ── Defaults ─────────────────────────────────────────────────────────────────
SUITE="measles"
PHASE="both"
CONTINUE_DIR=""
SERVER=""          # set after parsing --suite
PYTHON="/usr/bin/python3.11"
MAX_ITER=3
SMOKE_THRESHOLD=""   # empty => use the per-suite default set in the case block below
FORCE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --suite)            SUITE="$2";            shift 2 ;;
    --phase)            PHASE="$2";            shift 2 ;;
    --continue)         CONTINUE_DIR="$2";     shift 2 ;;
    --server)           SERVER="$2";           shift 2 ;;
    --python)           PYTHON="$2";           shift 2 ;;
    --max-iter)         MAX_ITER="$2";         shift 2 ;;
    --smoke-threshold)  SMOKE_THRESHOLD="$2";  shift 2 ;;
    --force)            FORCE="--force";       shift 1 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

case "$PHASE" in
  smoke|full|both) ;;
  *) echo "Unknown phase: $PHASE (expected 'smoke', 'full', or 'both')" >&2; exit 1 ;;
esac

# ── Per-suite configuration ───────────────────────────────────────────────────
case "$SUITE" in
  measles)
    SERVER="${SERVER:-http://localhost:9766/mcp}"
    SUITE_DIR="prompt_test_suite_measles"
    SMOKE_PROMPTS="p01,p02,p04,p07,p08,p13"
    FULL_PROMPTS="p03,p05,p06,p09,p10,p11,p12,p14,p15,p16,p17,p18,p19,p20"
    PASS_THRESHOLD=18
    SMOKE_DEFAULT=5
    SUITE_TOTAL=20
    ;;
  core)
    SERVER="${SERVER:-http://localhost:9765/mcp}"
    SUITE_DIR="prompt_test_suite_core"
    SMOKE_PROMPTS="p01,p03,p05,p06,p07,p08"
    FULL_PROMPTS="p02,p04,p09,p10,p11,p12,p13,p14,p15,p16,p17,p18,p19,p20"
    PASS_THRESHOLD=18
    SMOKE_DEFAULT=5
    SUITE_TOTAL=20
    ;;
  generic)
    # Reordered by category (sanity -> dynamics -> feature -> behavioral -> repro ->
    # extensibility -> integration); smoke set spans one prompt per category.
    SERVER="${SERVER:-http://localhost:9767/mcp}"
    SUITE_DIR="prompt_test_suite_generic"
    SMOKE_PROMPTS="p01,p04,p08,p12,p16,p19"
    FULL_PROMPTS="p02,p03,p05,p06,p07,p09,p10,p11,p13,p14,p15,p17,p18,p20,p21"
    PASS_THRESHOLD=19
    SMOKE_DEFAULT=5
    SUITE_TOTAL=21
    ;;
  *)
    echo "Unknown suite: $SUITE (expected 'measles', 'core', or 'generic')" >&2
    exit 1
    ;;
esac

# Apply the per-suite smoke-gate default unless the user overrode --smoke-threshold.
SMOKE_THRESHOLD="${SMOKE_THRESHOLD:-$SMOKE_DEFAULT}"

# When running --phase full without --continue, run all 20 prompts (not just the non-smoke ones)
ALL_PROMPTS="${SMOKE_PROMPTS},${FULL_PROMPTS}"
if [[ "$PHASE" == "full" && -z "$CONTINUE_DIR" ]]; then
    FULL_PROMPTS="$ALL_PROMPTS"
fi

TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")
BASE_OUT="${SUITE_DIR}/output/suite_${TIMESTAMP}"
FULL_OUT="${BASE_OUT}/full"

if [[ -n "$CONTINUE_DIR" && "$PHASE" == "full" ]]; then
    SMOKE_OUT="${CONTINUE_DIR}/smoke"
    if [[ ! -f "${SMOKE_OUT}/iterative_summary.json" ]]; then
        echo "ERROR: --continue dir has no smoke/iterative_summary.json: ${SMOKE_OUT}" >&2
        exit 1
    fi
    SMOKE_PASSED=$($PYTHON -c "
import json; r=json.loads(open('${SMOKE_OUT}/iterative_summary.json').read())
print(sum(1 for x in r if x['passed']))
")
    SMOKE_TOTAL=$($PYTHON -c "
import json; r=json.loads(open('${SMOKE_OUT}/iterative_summary.json').read())
print(len(r))
")
    echo "Continuing from: ${CONTINUE_DIR}"
    echo "Prior smoke: ${SMOKE_PASSED}/${SMOKE_TOTAL} passed"
else
    SMOKE_OUT="${BASE_OUT}/smoke"
fi

mkdir -p "$FULL_OUT"
[[ "$PHASE" != "full" || -z "$CONTINUE_DIR" ]] && mkdir -p "$SMOKE_OUT"

echo "════════════════════════════════════════════════════════════"
echo "TEST SUITE [${SUITE}] phase=${PHASE}  —  $(date)"
echo "Server:     $SERVER"
echo "Max iter:   $MAX_ITER per prompt"
echo "Output:     $BASE_OUT"
echo "════════════════════════════════════════════════════════════"

# ── Phase 1: SMOKE ────────────────────────────────────────────────────────────

if [[ "$PHASE" == "full" ]]; then
    # If not continuing from a prior smoke run, treat smoke as passed for gate purposes
    [[ -z "$CONTINUE_DIR" ]] && SMOKE_PASSED=$SMOKE_THRESHOLD
else

echo ""
echo "┌─ SMOKE (${SMOKE_PROMPTS})"
echo ""

$PYTHON iterative_test_runner.py \
    --server "$SERVER" \
    --python "$PYTHON" \
    --max-iter "$MAX_ITER" \
    --suite-dir "$SUITE_DIR" \
    --prompts "$SMOKE_PROMPTS" \
    --out-dir "$SMOKE_OUT" \
    --label "SMOKE" \
    ${FORCE} \
    2>&1 | tee "${BASE_OUT}/smoke.log"

SMOKE_RC=${PIPESTATUS[0]}

SMOKE_PASSED=$(grep "__TOTALS__" "${BASE_OUT}/smoke.log" | grep -o 'passed=[0-9]*' | cut -d= -f2 || echo 0)
SMOKE_TOTAL=$(grep "__TOTALS__" "${BASE_OUT}/smoke.log" | grep -o 'total=[0-9]*' | cut -d= -f2 || echo 6)

echo ""
echo "└─ SMOKE RESULT: ${SMOKE_PASSED}/${SMOKE_TOTAL} passed"

if [ "${SMOKE_PASSED:-0}" -lt "$SMOKE_THRESHOLD" ]; then
    echo ""
    echo "❌ SMOKE GATE FAILED (${SMOKE_PASSED}/${SMOKE_TOTAL} < threshold ${SMOKE_THRESHOLD})"
    echo "   Skipping full suite. Fix smoke failures before proceeding."
    echo ""
    $PYTHON - "$SMOKE_OUT/iterative_summary.json" << 'PYEOF'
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

fi  # end --phase full skip

if [[ "$PHASE" == "smoke" ]]; then
    echo ""
    echo "Overall: ${SMOKE_PASSED}/${SMOKE_TOTAL} passed (smoke only)"
    echo "Output:  ${BASE_OUT}"
    [ "${SMOKE_PASSED:-0}" -ge "$SMOKE_THRESHOLD" ] && exit 0 || exit 1
fi

# ── Phase 2: FULL (remaining prompts) ────────────────────────────────────────

echo ""
echo "┌─ FULL (${FULL_PROMPTS})"
echo ""

$PYTHON iterative_test_runner.py \
    --server "$SERVER" \
    --python "$PYTHON" \
    --max-iter "$MAX_ITER" \
    --suite-dir "$SUITE_DIR" \
    --prompts "$FULL_PROMPTS" \
    --out-dir "$FULL_OUT" \
    --label "FULL" \
    ${FORCE} \
    2>&1 | tee "${BASE_OUT}/full.log"

FULL_RC=${PIPESTATUS[0]}

FULL_PASSED=$(grep "__TOTALS__" "${BASE_OUT}/full.log" | grep -o 'passed=[0-9]*' | cut -d= -f2 || echo 0)
_FULL_EXPECTED=$(tr ',' '\n' <<< "$FULL_PROMPTS" | grep -c .)
FULL_TOTAL=$(grep "__TOTALS__" "${BASE_OUT}/full.log" | grep -o 'total=[0-9]*' | cut -d= -f2 || echo "$_FULL_EXPECTED")

echo ""
echo "└─ FULL RESULT: ${FULL_PASSED}/${FULL_TOTAL} passed"

# ── Combined report ───────────────────────────────────────────────────────────

echo ""
echo "════════════════════════════════════════════════════════════"
echo "COMBINED REPORT"
echo "════════════════════════════════════════════════════════════"

$PYTHON - "$SMOKE_OUT/iterative_summary.json" "$FULL_OUT/iterative_summary.json" << 'PYEOF'
import json, sys
from pathlib import Path

results = []
for path in sys.argv[1:]:
    p = Path(path)
    if p.exists():
        results.extend(json.loads(p.read_text()))

results.sort(key=lambda r: r["label"])

passed_1     = [r for r in results if r["passed"] and r["passed_on_attempt"] == 1]
passed_retry = [r for r in results if r["passed"] and r.get("passed_on_attempt", 0) > 1]
never        = [r for r in results if not r["passed"]]

print(f"{'Prompt':<8} {'Result':<8} {'Attempts':<10} {'Error sequence'}")
print("─" * 70)
for r in results:
    status = "PASS" if r["passed"] else "FAIL"
    atts = r.get("passed_on_attempt")
    att_str = f"{atts}/{r['attempts_taken']}" if r["passed"] else f"-/{r['attempts_taken']}"
    seq = r.get("error_sequence", [])
    seq_str = " → ".join(seq[:-1] + ["✅"]) if r["passed"] else " → ".join(seq)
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

if [[ "$PHASE" == "full" && -z "$CONTINUE_DIR" ]]; then
    # Full ran all prompts; smoke count is synthetic, don't double-count
    TOTAL_PASSED=$FULL_PASSED
else
    TOTAL_PASSED=$((${SMOKE_PASSED:-0} + ${FULL_PASSED:-0}))
fi
TOTAL_ALL=$SUITE_TOTAL

echo ""
echo "Overall: ${TOTAL_PASSED}/${TOTAL_ALL} passed"
echo "Output:  ${BASE_OUT}"

if [ $TOTAL_PASSED -ge $PASS_THRESHOLD ]; then
    exit 0
else
    exit 1
fi
