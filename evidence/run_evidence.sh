#!/usr/bin/env bash
# Reproduce the submission evidence: both policies on all five public cases.
#
# Version history
# - v1.0 (2026-12-09): first version. 10 submission runs + starter baseline
#   (busy, outage) used in the memo. Writes run-output.txt with every command.
# - v1.1 (2026-12-09): starter baseline now covers all five cases (the memo
#   figure reads only saved files).
#
# Run from anywhere:   bash evidence/run_evidence.sh
# Outputs (in evidence/):
#   <case>-policy.json        recommended policy (policy.json)
#   <case>-alternative.json   alternative policy (alternative.json)
#   baseline/<case>-starter.json, baseline/<case>-starter-trace.txt
#   run-output.txt            header (versions, file hashes) + each command and its terminal output

set -u
cd "$(dirname "$0")/.."

OUT=evidence
LOG="$OUT/run-output.txt"
CASES="healthy busy outage medium large"
mkdir -p "$OUT/baseline"

{
  echo "# Evidence run $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# $(python3 --version 2>&1)"
  echo "# sha256 of inputs:"
  sha256sum policy.json alternative.json analysis/starter-policy.json netlab/*.py | sed 's/^/#   /'
  echo
} > "$LOG"

fails=0
run() {                      # run one command, append command + output to the log
  echo "\$ $*" >> "$LOG"
  "$@" >> "$LOG" 2>&1
  local rc=$?
  echo "# exit status: $rc" >> "$LOG"
  echo >> "$LOG"
  [ "$rc" -eq 0 ] || fails=$((fails + 1))
}

# ---- 10 submission runs ----------------------------------------------------
for policy in policy alternative; do
  for case in $CASES; do
    run python3 -m netlab --case "$case" --policy "$policy.json" --out "$OUT/$case-$policy.json"
  done
done

# ---- starter baseline for the memo and figure (reference only) --------------
for case in $CASES; do
  run python3 -m netlab --case "$case" --policy analysis/starter-policy.json \
      --out "$OUT/baseline/$case-starter.json"
done
python3 -m netlab --case busy --policy analysis/starter-policy.json --trace log-debris \
    > "$OUT/baseline/busy-starter-trace.txt"
python3 -m netlab --case outage --policy analysis/starter-policy.json --trace turn-4-replay-tag \
    > "$OUT/baseline/outage-starter-trace.txt"

echo "done: $fails failing run(s). Log: $LOG"
exit "$fails"
