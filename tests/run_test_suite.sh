#!/usr/bin/env bash

set -uo pipefail

PROMPTS=prompt_test_suite/prompts
BASE_OUT=prompt_test_suite/output
SERVER=http://4.155.180.84/mcp
#SERVER=http://172.179.90.171/mcp  # prod

# Create timestamp (sortable, no spaces)
TIMESTAMP=$(date +"%Y-%m-%d_%H-%M-%S")

# New run-specific output directory
OUT="$BASE_OUT/run_$TIMESTAMP"

mkdir -p "$OUT"

echo "Output directory: $OUT"
echo "Server: $SERVER"
echo ""

run_one() {
  local f="$1"
  local label
  label=$(basename "$f" _prompt.txt)
  local log="$OUT/${label}.log"

  python3.11 run_prompt.py "$f" \
      --server "$SERVER" \
      --python /usr/bin/python3.11 \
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
export OUT SERVER

# Run prompts sequentially
for f in $PROMPTS/p{01..20}_prompt.txt; do
  run_one "$f"
done

echo ""
echo "Logs in: $OUT/"
echo "Full per-prompt output: $OUT/p##.log"

# --- Output validation ---
echo ""
echo "─────────────────────────────────────────"
echo "Output validation"
echo "─────────────────────────────────────────"
python3.11 validate_run.py "$OUT" --python "$PYTHON"
VALID_RC=$?

echo ""
if [ $VALID_RC -eq 0 ]; then
  echo "All passing prompts produced valid output."
else
  echo "One or more passing prompts produced invalid output (WRONG above)."
fi

exit $VALID_RC
