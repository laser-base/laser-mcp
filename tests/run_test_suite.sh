#!/usr/bin/env bash

set -uo pipefail

PROMPTS=prompt_test_suite/prompts
BASE_OUT=prompt_test_suite/output
SERVER=${SERVER:-http://4.155.180.84/mcp}
PYTHON=${PYTHON:-/usr/bin/python3.11}
SMOKE=0
EXPECTED_MODEL=${EXPECTED_MODEL:-}

# Parse arguments
while [[ $# -gt 0 ]]; do
  case "$1" in
    --server)   SERVER="$2";         shift 2 ;;
    --python)   PYTHON="$2";         shift 2 ;;
    --smoke)    SMOKE=1;             shift   ;;
    --expect-model) EXPECTED_MODEL="$2"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

# --- Server identity check ---
echo "Checking server identity..."
SERVER_INFO=$($PYTHON server_info.py "$SERVER" 2>/dev/null)

if [ -z "$SERVER_INFO" ] || [ "$SERVER_INFO" = "{}" ]; then
  echo ""
  echo "⚠️  WARNING: Could not retrieve server identity (version_info call failed)."
  echo "   Proceeding anyway, but results may not be trustworthy."
  echo ""
else
  ACTUAL_MODEL=$(echo "$SERVER_INFO" | $PYTHON -c "import json,sys; d=json.load(sys.stdin); print(d.get('generation_model','unknown'))")
  ACTUAL_VERSION=$(echo "$SERVER_INFO" | $PYTHON -c "import json,sys; d=json.load(sys.stdin); print(d.get('server_version','unknown'))")
  ACTUAL_CHUNKS=$(echo "$SERVER_INFO" | $PYTHON -c "import json,sys; d=json.load(sys.stdin); print(d.get('vectorstore_chunk_count','?'))")

  echo ""
  echo "Server:           $SERVER"
  echo "Server version:   $ACTUAL_VERSION"
  echo "Generation model: $ACTUAL_MODEL"
  echo "Vectorstore:      $ACTUAL_CHUNKS chunks"
  echo ""

  if [ -n "$EXPECTED_MODEL" ] && [ "$ACTUAL_MODEL" != "$EXPECTED_MODEL" ]; then
    echo "❌ ERROR: Expected model '$EXPECTED_MODEL' but server is running '$ACTUAL_MODEL'."
    echo "   Aborting. Fix the server config or pass --expect-model $ACTUAL_MODEL to override."
    exit 2
  fi
fi

# Create timestamp (sortable, no spaces)
TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")

# Smoke test uses a representative subset of prompts
if [ $SMOKE -eq 1 ]; then
  PROMPT_LIST="p01 p02 p04 p07 p08 p13"
  OUT="$BASE_OUT/smoke_$TIMESTAMP"
else
  PROMPT_LIST="p01 p02 p03 p04 p05 p06 p07 p08 p09 p10 p11 p12 p13 p14 p15 p16 p17 p18 p19 p20"
  OUT="$BASE_OUT/run_$TIMESTAMP"
fi

mkdir -p "$OUT"

echo "Output directory: $OUT"
echo ""

run_one() {
  local f="$1"
  local label
  label=$(basename "$f" _prompt.txt)
  local log="$OUT/${label}.log"

  $PYTHON run_prompt.py "$f" \
      --server "$SERVER" \
      --python "$PYTHON" \
      --out-dir "$OUT" \
      > "$log" 2>&1

  local rc=$?
  if [ $rc -eq 0 ]; then
    echo "PASS  $label"
  else
    local last
    last=$(grep -E "FAIL|Error|error" "$log" | tail -1)
    echo "FAIL  $label  |  $last"
  fi
}

export -f run_one
export OUT SERVER PYTHON

for label in $PROMPT_LIST; do
  run_one "$PROMPTS/${label}_prompt.txt"
done

echo ""
echo "Logs in: $OUT/"
echo "Full per-prompt output: $OUT/p##.log"

# --- Output validation ---
echo ""
echo "─────────────────────────────────────────"
echo "Output validation"
echo "─────────────────────────────────────────"
$PYTHON validate_run.py "$OUT" --python "$PYTHON"
VALID_RC=$?

echo ""
if [ $VALID_RC -eq 0 ]; then
  echo "All passing prompts produced valid output."
else
  echo "One or more passing prompts produced invalid output (WRONG above)."
fi

exit $VALID_RC
