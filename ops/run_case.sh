#!/usr/bin/env bash
# Live-review helper (wrapper). The work is done by ops/run_case.py.
#
# Version history
# - v1.0 (2026-12-09): first version (bash: runs both policies, prints the link).
# - v2.0 (2026-12-09): now only calls ops/run_case.py, which also predicts first and
#   pauses before running. Python works on Windows too.
#
# Usage:  bash ops/run_case.sh path/to/case.json [--no-pause] [--port N]
exec python3 "$(dirname "$0")/run_case.py" "$@"
